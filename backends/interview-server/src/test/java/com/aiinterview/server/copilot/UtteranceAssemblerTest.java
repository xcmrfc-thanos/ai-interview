package com.aiinterview.server.copilot;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

class UtteranceAssemblerTest {

    @Test
    void ignoresCandidateSpeech() {
        UtteranceAssembler assembler = new UtteranceAssembler();
        UtteranceDecision decision = assembler.acceptFinal("我的回答", "candidate", 1000L);
        assertEquals(UtteranceDecision.Action.IGNORE, decision.action());
    }

    @Test
    void completesQuestionWithFeature() {
        UtteranceAssembler assembler = new UtteranceAssembler();
        UtteranceDecision decision = assembler.acceptFinal("请介绍一下你自己", "interviewer", 1000L);
        assertTrue(decision.isComplete());
        assertEquals("question_feature", decision.reason());
    }

    @Test
    void awaitsShortQuestionPrefix() {
        UtteranceAssembler assembler = new UtteranceAssembler();
        UtteranceDecision decision = assembler.acceptFinal("请介绍", "interviewer", 1000L);
        assertFalse(decision.isComplete());
        assertEquals("awaiting_context", decision.reason());
    }

    @Test
    void questionWordMidSentenceCountsAsQuestion() {
        // 「……是怎么确定的」既不以疑问词开头也不以其结尾，原先永远不会被判为问题（与 Flask 同一用例）
        for (String text : new String[] {"你们的限流阈值是怎么确定的", "分库分表的时候有哪些考虑", "这个接口的超时一般设多少合适"}) {
            UtteranceDecision decision = new UtteranceAssembler().acceptFinal(text, "interviewer", 1000L);
            assertTrue(decision.isComplete(), text);
            assertEquals("question_feature", decision.reason());
        }
    }

    @Test
    void flushPendingCompletesFinalAfterSilence() {
        UtteranceAssembler assembler = new UtteranceAssembler();
        UtteranceDecision waiting = assembler.acceptFinal("接下来聊聊你在订单系统里做的限流方案", "interviewer", 1000L);
        assertEquals("awaiting_silence", waiting.reason());
        assertEquals("接下来聊聊你在订单系统里做的限流方案", assembler.pendingFinal());
        assertEquals("not_silent_yet", assembler.flushPending(1500L).reason());

        UtteranceDecision flushed = assembler.flushPending(1000L + UtteranceAssembler.SILENCE_MS);

        assertTrue(flushed.isComplete());
        assertEquals("silence_timeout", flushed.reason());
        assertNull(assembler.pendingFinal());
        assertEquals("no_pending", assembler.flushPending(9000L).reason());
        // 同一句话的迟到 final 不再触发一次
        assertEquals("duplicate_final",
            assembler.acceptFinal("接下来聊聊你在订单系统里做的限流方案", "interviewer", 9100L).reason());
    }

    @Test
    void flushPendingCompletesShortPrefixedQuestionButNotBarePrefix() {
        UtteranceAssembler assembler = new UtteranceAssembler();
        assertEquals("awaiting_context", assembler.acceptFinal("说说你的项目", "interviewer", 1000L).reason());
        UtteranceDecision flushed = assembler.flushPending(2000L);
        assertTrue(flushed.isComplete());
        assertEquals("说说你的项目", flushed.text());

        UtteranceAssembler bare = new UtteranceAssembler();
        bare.acceptFinal("请问", "interviewer", 1000L);
        assertFalse(bare.flushPending(5000L).isComplete());
    }

    @Test
    void candidateSpeechLeavesNothingToFlush() {
        UtteranceAssembler assembler = new UtteranceAssembler();
        assembler.acceptFinal("我们当时用的令牌桶", "candidate", 1000L);
        assertNull(assembler.pendingFinal());
    }
}
