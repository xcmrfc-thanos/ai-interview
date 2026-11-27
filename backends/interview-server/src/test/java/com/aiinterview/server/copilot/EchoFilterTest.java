package com.aiinterview.server.copilot;

import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicLong;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class EchoFilterTest {

    @Test
    void detectsMicrophoneEchoOfRecentSystemSpeech() {
        AtomicLong now = new AtomicLong(100_000L);
        EchoFilter echo = new EchoFilter(now::get);
        echo.recordSystem("请介绍一下你最有代表性的项目，以及你在里面的角色。", true);
        assertTrue(echo.isEcho("介绍一下你最有代表性的项目以及你在里面的角色"));
        assertFalse(echo.isEcho("我负责交易链路重构，把下单延迟降了七成"));
        assertFalse(echo.isEcho("好的"));
        now.addAndGet(30_000L);
        assertFalse(echo.isEcho("介绍一下你最有代表性的项目以及你在里面的角色"));
    }

    @Test
    void partialSystemSpeechAlsoCounts() {
        EchoFilter echo = new EchoFilter();
        echo.recordSystem("你们的限流阈值是怎么", false);
        assertTrue(echo.isEcho("你们的限流阈值是怎么"));
    }
}
