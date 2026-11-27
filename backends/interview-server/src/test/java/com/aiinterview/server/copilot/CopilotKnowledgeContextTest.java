package com.aiinterview.server.copilot;

import org.junit.jupiter.api.Test;

import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class CopilotKnowledgeContextTest {

    private static Map<String, Object> item(String title, String question, String answer) {
        Map<String, Object> row = new HashMap<>();
        row.put("title", title);
        row.put("question", question);
        row.put("standard_answer", answer);
        row.put("tech_tags", "[]");
        return row;
    }

    private static final List<Map<String, Object>> KNOWLEDGE = Arrays.asList(
        item("Redis 缓存击穿与雪崩", "缓存击穿、穿透、雪崩分别是什么？", "热点 key 过期"),
        item("Kafka 消息不丢", "Kafka 如何保证消息不丢失？", "acks=all"),
        item("秒杀系统设计", "如何设计一个秒杀系统？", "令牌桶"),
        item("Go GMP 调度模型", "讲讲 Go 的 GMP 调度模型", "G 为协程"));

    @Test
    void colloquialChineseQuestionsRetrieveTheRightItem() {
        CopilotSessionContext context = new CopilotSessionContext(1L, "JD", "简历", KNOWLEDGE);
        assertEquals("Redis 缓存击穿与雪崩", context.retrieveKnowledge("缓存击穿了你一般怎么处理").get(0).get("title"));
        assertEquals("Kafka 消息不丢", context.retrieveKnowledge("消息队列怎么保证不丢消息").get(0).get("title"));
        assertEquals("秒杀系统设计", context.retrieveKnowledge("说说你会怎么设计秒杀").get(0).get("title"));
        assertEquals("Go GMP 调度模型", context.retrieveKnowledge("协程调度是怎么回事").get(0).get("title"));
        assertTrue(context.retrieveKnowledge("你一般怎么处理").isEmpty());
    }

    @Test
    void contextIncludesKnowledgeAndBoundedResumeDigest() {
        String parsed = "{\"extracted_text\":\"" + new String(new char[10000]).replace('\0', '经') + "\","
            + "\"ai_analysis\":{\"姓名\":\"林一\",\"技能\":[\"Go\",\"Redis\"]}}";
        String digest = CopilotSessionContext.resumeDigest(parsed);
        assertTrue(digest.contains("林一") && digest.contains("Go、Redis"));
        assertFalse(digest.contains("经经经"));
        String text = new CopilotSessionContext(1L, "JD", digest, KNOWLEDGE).buildLlmContext("缓存击穿怎么办");
        assertTrue(text.contains("知识片段：Redis 缓存击穿与雪崩"));
        assertTrue(text.length() < 4000);
    }
}
