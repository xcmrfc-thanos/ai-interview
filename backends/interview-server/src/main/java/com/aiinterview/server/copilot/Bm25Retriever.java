package com.aiinterview.server.copilot;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 轻量中文检索：中文相邻两字切分 + 英文 / 数字整词，BM25 打分。
 * 与 Flask services/retrieval.py 同一分词、停用二元组与参数（k1=1.2, b=0.75）。
 */
public final class Bm25Retriever {

    private static final Pattern TOKEN = Pattern.compile("[\\u4e00-\\u9fff]+|[a-z0-9][a-z0-9_.+#-]*");
    static final Set<String> STOP_GRAMS = new HashSet<>(Arrays.asList(
        "怎么", "什么", "如何", "为什", "么样", "一下", "一般", "你会", "说说", "讲讲", "谈谈", "你们",
        "我们", "你的", "我的", "的是", "是什", "么处", "怎样", "哪些", "有没", "没有", "可以", "能否",
        "介绍", "请问", "一个", "这个", "那个", "时候", "如果", "的话", "处理", "问题", "觉得", "回事"));
    private static final double K1 = 1.2;
    private static final double B = 0.75;

    /** 带权字段：文本 + 权重。 */
    public static final class Field {
        final String text;
        final int weight;

        public Field(String text, int weight) {
            this.text = text == null ? "" : text;
            this.weight = weight;
        }
    }

    /** 文档：id + 带权字段。 */
    public static final class Doc {
        final long id;
        final List<Field> fields;

        public Doc(long id, List<Field> fields) {
            this.id = id;
            this.fields = fields;
        }
    }

    private Bm25Retriever() {
    }

    public static List<String> tokenize(String text) {
        List<String> tokens = new ArrayList<>();
        Matcher m = TOKEN.matcher(text == null ? "" : text.toLowerCase(Locale.ROOT));
        while (m.find()) {
            String run = m.group();
            char first = run.charAt(0);
            if (first >= '一' && first <= '鿿') {
                if (run.length() == 1) {
                    tokens.add(run);
                }
                for (int i = 0; i + 1 < run.length(); i++) {
                    tokens.add(run.substring(i, i + 2));
                }
            } else {
                tokens.add(run);
            }
        }
        return tokens;
    }

    public static List<String> queryTerms(String text) {
        Set<String> terms = new LinkedHashSet<>();
        for (String token : tokenize(text)) {
            if (!STOP_GRAMS.contains(token)) {
                terms.add(token);
            }
        }
        return new ArrayList<>(terms);
    }

    /** 返回按得分降序的文档 id（得分 > 0），最多 topK 个。 */
    public static List<Long> rank(String query, List<Doc> docs, int topK) {
        List<String> terms = queryTerms(query);
        List<Long> result = new ArrayList<>();
        if (terms.isEmpty() || docs.isEmpty()) {
            return result;
        }
        List<Map<String, Integer>> bags = new ArrayList<>();
        double totalLength = 0;
        for (Doc doc : docs) {
            Map<String, Integer> bag = new HashMap<>();
            for (Field field : doc.fields) {
                for (String token : tokenize(field.text)) {
                    bag.merge(token, field.weight, Integer::sum);
                }
            }
            bags.add(bag);
            totalLength += bag.values().stream().mapToInt(Integer::intValue).sum();
        }
        double avgLength = totalLength == 0 ? 1.0 : totalLength / docs.size();
        Map<String, Integer> df = new HashMap<>();
        for (Map<String, Integer> bag : bags) {
            for (String term : terms) {
                if (bag.containsKey(term)) {
                    df.merge(term, 1, Integer::sum);
                }
            }
        }
        int n = docs.size();
        List<double[]> scored = new ArrayList<>();
        for (int i = 0; i < n; i++) {
            Map<String, Integer> bag = bags.get(i);
            double length = bag.values().stream().mapToInt(Integer::intValue).sum();
            double score = 0;
            for (String term : terms) {
                Integer tf = bag.get(term);
                if (tf == null) {
                    continue;
                }
                int d = df.getOrDefault(term, 0);
                double idf = Math.log(1 + (n - d + 0.5) / (d + 0.5));
                score += idf * tf * (K1 + 1) / (tf + K1 * (1 - B + B * length / avgLength));
            }
            if (score > 0) {
                scored.add(new double[] {score, i});
            }
        }
        scored.sort((a, b) -> Double.compare(b[0], a[0]));
        for (int i = 0; i < Math.min(topK, scored.size()); i++) {
            result.add(docs.get((int) scored.get(i)[1]).id);
        }
        return result;
    }
}
