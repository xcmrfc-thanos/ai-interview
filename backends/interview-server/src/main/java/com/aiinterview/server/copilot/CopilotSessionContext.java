package com.aiinterview.server.copilot;

import com.aiinterview.server.db.CopilotDao;
import com.aiinterview.server.db.PlanDao;
import com.aiinterview.server.db.ResumeDao;
import com.alibaba.fastjson2.JSON;
import com.alibaba.fastjson2.JSONArray;
import com.alibaba.fastjson2.JSONObject;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * Copilot 会话级上下文：启动时一次加载岗位、简历摘要与本人知识库，回答生成期间不再查库。
 * 每个问题的提示词 = 问题 + 岗位要求 + 简历摘要（≤2500 字）+ BM25 检索出的知识（≤3 条），与 Flask 一致。
 */
public final class CopilotSessionContext {

    static final int RESUME_DIGEST_CHARS = 2500;
    static final int JD_CHARS = 2000;
    static final int KNOWLEDGE_TOP_K = 3;
    static final int KNOWLEDGE_ANSWER_CHARS = 600;

    private final long planId;
    private final String jobDescription;
    private final String resumeSummary;
    private final List<Map<String, Object>> knowledge;

    CopilotSessionContext(long planId, String jobDescription, String resumeSummary) {
        this(planId, jobDescription, resumeSummary, Collections.emptyList());
    }

    CopilotSessionContext(long planId, String jobDescription, String resumeSummary,
                          List<Map<String, Object>> knowledge) {
        this.planId = planId;
        this.jobDescription = truncate(jobDescription == null ? "" : jobDescription, JD_CHARS);
        this.resumeSummary = resumeSummary == null ? "" : resumeSummary;
        this.knowledge = knowledge == null ? Collections.emptyList() : knowledge;
    }

    /** 从数据库加载会话关联的计划、简历摘要与本人已启用的知识条目。 */
    public static CopilotSessionContext load(long sessionId, long userId) {
        Map<String, Object> session = CopilotDao.findSession(sessionId, userId);
        if (session == null) {
            return empty();
        }
        long planId = ((Number) session.get("plan_id")).longValue();
        Map<String, Object> plan = PlanDao.findPlan(planId, userId);
        Object resumeId = plan == null ? null : plan.get("resume_id");
        Map<String, Object> resume = resumeId == null ? null : ResumeDao.findById(((Number) resumeId).longValue());
        String jd = plan == null ? "" : String.valueOf(plan.get("job_description"));
        String digest = resume == null ? "" : resumeDigest(resume.get("parsed_data"));
        List<Map<String, Object>> items = new ArrayList<>();
        for (Map<String, Object> row : PlanDao.listKnowledge(userId, null, null)) {
            Object enabled = row.get("is_enabled");
            if (enabled == null || "1".equals(String.valueOf(enabled)) || "true".equalsIgnoreCase(String.valueOf(enabled))) {
                items.add(row);
            }
        }
        return new CopilotSessionContext(planId, jd, digest, items);
    }

    /** 构造 LLM 用户上下文文本。 */
    public String buildLlmContext(String question) {
        StringBuilder out = new StringBuilder();
        out.append("面试官问题：").append(question == null ? "" : question)
            .append("\n岗位要求：").append(jobDescription)
            .append("\n简历摘要：").append(resumeSummary);
        List<Map<String, Object>> hits = retrieveKnowledge(question);
        for (Map<String, Object> item : hits) {
            out.append("\n知识片段：").append(str(item.get("title")));
            String points = String.join("；", jsonList(item.get("answer_points")));
            if (!points.isEmpty()) {
                out.append("｜要点：").append(points);
            }
            String answer = str(item.get("standard_answer"));
            if (!answer.isEmpty()) {
                out.append("｜参考：").append(truncate(answer, KNOWLEDGE_ANSWER_CHARS));
            }
        }
        return out.toString();
    }

    /** BM25 检索最相关的知识条目；至少命中问题本身的一个词，避免只靠岗位标签带进无关条目。 */
    List<Map<String, Object>> retrieveKnowledge(String question) {
        if (knowledge.isEmpty() || question == null || question.trim().isEmpty()) {
            return Collections.emptyList();
        }
        List<Bm25Retriever.Doc> docs = new ArrayList<>();
        for (int i = 0; i < knowledge.size(); i++) {
            docs.add(new Bm25Retriever.Doc(i, fields(knowledge.get(i))));
        }
        Set<String> own = new HashSet<>(Bm25Retriever.queryTerms(question));
        List<Map<String, Object>> hits = new ArrayList<>();
        for (Long index : Bm25Retriever.rank(question, docs, KNOWLEDGE_TOP_K)) {
            Map<String, Object> item = knowledge.get(index.intValue());
            Set<String> tokens = new HashSet<>();
            for (Bm25Retriever.Field field : fields(item)) {
                tokens.addAll(Bm25Retriever.tokenize(field.text));
            }
            tokens.retainAll(own);
            if (!tokens.isEmpty()) {
                hits.add(item);
            }
        }
        return hits;
    }

    private static List<Bm25Retriever.Field> fields(Map<String, Object> item) {
        return Arrays.asList(
            new Bm25Retriever.Field(str(item.get("title")), 3),
            new Bm25Retriever.Field(str(item.get("question")), 3),
            new Bm25Retriever.Field(String.join(" ", jsonList(item.get("tech_tags"))) + " " + str(item.get("category")), 2),
            new Bm25Retriever.Field(String.join(" ", jsonList(item.get("answer_points"))) + " "
                + str(item.get("core_conclusion")), 1),
            new Bm25Retriever.Field(str(item.get("standard_answer")), 1));
    }

    /**
     * 简历事实摘要：优先用 LLM 结构化分析结果压成「字段: 值」行，缺失时回落原文开头。
     * 原实现每个问题都塞整份 parsed_data（含原文全文 + AI 分析）且没有长度上限。
     */
    public static String resumeDigest(Object parsedData) {
        Object data = parsedData;
        if (data instanceof String) {
            try {
                data = JSON.parse((String) data);
            } catch (RuntimeException e) {
                return truncate((String) parsedData, RESUME_DIGEST_CHARS);
            }
        }
        if (!(data instanceof JSONObject)) {
            return "";
        }
        JSONObject json = (JSONObject) data;
        List<String> lines = new ArrayList<>();
        Object analysis = json.get("ai_analysis");
        if (analysis instanceof JSONObject && !((JSONObject) analysis).isEmpty()) {
            flatten(analysis, "", lines, 0);
        } else {
            JSONArray keywords = json.getJSONArray("keywords");
            if (keywords != null && !keywords.isEmpty()) {
                lines.add("技能关键词: " + String.join("、", keywords.toJavaList(String.class)));
            }
            String text = json.getString("extracted_text");
            if (text != null && !text.trim().isEmpty()) {
                lines.add(text.trim());
            }
        }
        return truncate(String.join("\n", lines), RESUME_DIGEST_CHARS);
    }

    private static void flatten(Object value, String prefix, List<String> lines, int depth) {
        if (value == null || depth > 4) {
            return;
        }
        if (value instanceof JSONObject) {
            for (Map.Entry<String, Object> entry : ((JSONObject) value).entrySet()) {
                flatten(entry.getValue(), prefix.isEmpty() ? entry.getKey() : prefix + "." + entry.getKey(), lines, depth + 1);
            }
        } else if (value instanceof JSONArray) {
            JSONArray array = (JSONArray) value;
            boolean scalar = array.stream().noneMatch(item -> item instanceof JSONObject || item instanceof JSONArray);
            if (scalar) {
                List<String> parts = new ArrayList<>();
                for (Object item : array) {
                    if (item != null && !String.valueOf(item).isEmpty()) {
                        parts.add(String.valueOf(item));
                    }
                }
                if (!parts.isEmpty()) {
                    lines.add(prefix + ": " + String.join("、", parts));
                }
            } else {
                for (Object item : array) {
                    flatten(item, prefix, lines, depth + 1);
                }
            }
        } else {
            String text = String.valueOf(value);
            if (!text.isEmpty()) {
                lines.add(prefix + ": " + text);
            }
        }
    }

    private static List<String> jsonList(Object value) {
        if (value == null) {
            return Collections.emptyList();
        }
        try {
            Object parsed = value instanceof String ? JSON.parse((String) value) : value;
            if (parsed instanceof List) {
                List<String> out = new ArrayList<>();
                for (Object item : (List<?>) parsed) {
                    if (item != null) {
                        out.add(String.valueOf(item));
                    }
                }
                return out;
            }
        } catch (RuntimeException ignored) {
            // 非 JSON：按空处理
        }
        return Collections.emptyList();
    }

    private static String str(Object value) {
        return value == null ? "" : String.valueOf(value);
    }

    private static String truncate(String text, int limit) {
        return text.length() <= limit ? text : text.substring(0, limit) + "…";
    }

    public long planId() {
        return planId;
    }

    public String jobDescription() {
        return jobDescription;
    }

    public String resumeSummary() {
        return resumeSummary;
    }

    private static CopilotSessionContext empty() {
        return new CopilotSessionContext(0L, "", "");
    }
}
