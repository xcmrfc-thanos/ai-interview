package com.aiinterview.server;

import org.junit.jupiter.api.Test;

import java.time.LocalDateTime;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** 与 Flask tests/utils/test_abuse_guard.py 同一组用例。 */
class AbuseGuardTest {

    private final AtomicLong clock = new AtomicLong(1_000_000L);
    private final AtomicReference<LocalDateTime> now =
        new AtomicReference<>(LocalDateTime.of(2026, 11, 27, 23, 0, 0));

    private AbuseGuard guard(Map<String, String> env) {
        return new AbuseGuard(clock::get, now::get, () -> env);
    }

    private static Map<String, String> env(String... pairs) {
        Map<String, String> map = new HashMap<>();
        for (int i = 0; i < pairs.length; i += 2) {
            map.put(pairs[i], pairs[i + 1]);
        }
        return map;
    }

    @Test
    void loginLocksAccountAfterFiveFailuresUntilOldestFailureExpires() {
        AbuseGuard guard = guard(env());
        for (int i = 0; i < AbuseGuard.LOGIN_MAX_FAILURES_PER_ACCOUNT - 1; i++) {
            guard.loginFailed("A@example.com", "203.0.113.5");
        }
        assertNull(guard.loginBlocked("a@example.com", "203.0.113.5"));

        guard.loginFailed("a@example.com", "203.0.113.5");
        AbuseGuard.Limited limited = guard.loginBlocked("a@example.com", "203.0.113.5");

        assertNotNull(limited);
        assertEquals(AbuseGuard.RATE_LIMITED, limited.errorCode);
        assertEquals(15 * 60, limited.retryAfter);
        assertTrue(limited.message.contains("15 分钟"));
        assertNull(guard.loginBlocked("a@example.com", "198.51.100.7"));
        assertNull(guard.loginBlocked("b@example.com", "203.0.113.5"));
        clock.addAndGet(AbuseGuard.LOGIN_WINDOW_MS);
        assertNull(guard.loginBlocked("a@example.com", "203.0.113.5"));
    }

    @Test
    void loginSuccessClearsAccountFailures() {
        AbuseGuard guard = guard(env());
        for (int i = 0; i < AbuseGuard.LOGIN_MAX_FAILURES_PER_ACCOUNT - 1; i++) {
            guard.loginFailed("a@example.com", null);
        }
        guard.loginSucceeded("a@example.com", null);
        guard.loginFailed("a@example.com", null);
        assertNull(guard.loginBlocked("a@example.com", null));
    }

    @Test
    void loginIpDimensionBlocksSprayingAcrossAccounts() {
        AbuseGuard guard = guard(env());
        for (int i = 0; i < AbuseGuard.LOGIN_MAX_FAILURES_PER_IP; i++) {
            guard.loginFailed("user" + i + "@example.com", "203.0.113.5");
        }
        assertEquals(AbuseGuard.RATE_LIMITED, guard.loginBlocked("fresh@example.com", "203.0.113.5").errorCode);
        assertNull(guard.loginBlocked("fresh@example.com", null));
    }

    @Test
    void registerLimitsSuccessfulSignupsPerIpOnly() {
        AbuseGuard guard = guard(env());
        for (int i = 0; i < AbuseGuard.REGISTER_MAX_PER_IP; i++) {
            assertNull(guard.registerBlocked("203.0.113.5"));
            guard.registerSucceeded("203.0.113.5");
        }
        assertEquals(AbuseGuard.RATE_LIMITED, guard.registerBlocked("203.0.113.5").errorCode);
        assertNull(guard.registerBlocked(null));
    }

    @Test
    void llmPerMinuteLimitAndWindowRecovery() {
        AbuseGuard guard = guard(env("LLM_USER_PER_MINUTE", "2", "LLM_USER_DAILY_LIMIT", "0"));
        assertNull(guard.acquireLlm(7, () -> false));
        assertNull(guard.acquireLlm(7, () -> false));
        AbuseGuard.Limited limited = guard.acquireLlm(7, () -> false);

        assertEquals(AbuseGuard.LLM_RATE_LIMITED, limited.errorCode);
        assertEquals(60, limited.retryAfter);
        assertNull(guard.acquireLlm(8, () -> false));
        clock.addAndGet(AbuseGuard.LLM_MINUTE_WINDOW_MS);
        assertNull(guard.acquireLlm(7, () -> false));
    }

    @Test
    void llmDailyQuotaResetsNextDayAndRejectedCallsDoNotConsumeMinuteWindow() {
        AbuseGuard guard = guard(env("LLM_USER_PER_MINUTE", "3", "LLM_USER_DAILY_LIMIT", "2"));
        assertNull(guard.acquireLlm(7, () -> false));
        assertNull(guard.acquireLlm(7, () -> false));
        AbuseGuard.Limited limited = guard.acquireLlm(7, () -> false);

        assertEquals(AbuseGuard.LLM_QUOTA_EXCEEDED, limited.errorCode);
        assertEquals(3600, limited.retryAfter);
        assertTrue(limited.message.contains("2 次"));
        now.set(LocalDateTime.of(2026, 11, 28, 0, 0, 1));
        assertNull(guard.acquireLlm(7, () -> false));
    }

    @Test
    void llmAdminIsExemptAndOnlyCheckedWhenLimitIsHit() {
        AtomicInteger calls = new AtomicInteger();
        AbuseGuard guard = guard(env("LLM_USER_PER_MINUTE", "1", "LLM_USER_DAILY_LIMIT", "0"));
        assertNull(guard.acquireLlm(1, () -> calls.incrementAndGet() > 0));
        assertEquals(0, calls.get());
        assertNull(guard.acquireLlm(1, () -> calls.incrementAndGet() > 0));
        assertEquals(1, calls.get());
    }

    @Test
    void llmZeroMeansUnlimitedAndBadValuesFallBackToDefaults() {
        AbuseGuard unlimited = guard(env("LLM_USER_PER_MINUTE", "0", "LLM_USER_DAILY_LIMIT", "0"));
        for (int i = 0; i < 500; i++) {
            assertNull(unlimited.acquireLlm(7, () -> false));
        }
        AbuseGuard fallback = guard(env("LLM_USER_PER_MINUTE", "abc", "LLM_USER_DAILY_LIMIT", ""));
        AbuseGuard.Limited last = null;
        for (int i = 0; i < 21; i++) {
            last = fallback.acquireLlm(7, () -> false);
        }
        assertEquals(AbuseGuard.LLM_RATE_LIMITED, last.errorCode);
    }

    @Test
    void clientIpIgnoresProxyHeadersUnlessTrustedAndFromProxy() {
        Map<String, String> spoofed = env("X-Real-IP", "198.51.100.9", "X-Forwarded-For", "198.51.100.9");
        Map<String, String> trusted = env("TRUST_PROXY_HEADERS", "1");

        assertNull(AbuseGuard.clientIp("127.0.0.1", name -> null, env()));
        assertNull(AbuseGuard.clientIp("127.0.0.1", spoofed::get, env()));
        assertEquals("203.0.113.5", AbuseGuard.clientIp("203.0.113.5", spoofed::get, env()));
        assertEquals("203.0.113.5", AbuseGuard.clientIp("203.0.113.5", spoofed::get, trusted));
        assertEquals("198.51.100.9", AbuseGuard.clientIp("127.0.0.1", spoofed::get, trusted));
        Map<String, String> chain = env("X-Forwarded-For", "1.2.3.4, 198.51.100.9");
        assertEquals("198.51.100.9", AbuseGuard.clientIp("10.0.0.2", chain::get, trusted));
        assertNull(AbuseGuard.clientIp(null, spoofed::get, trusted));
    }

    @Test
    void clientIpHandlesIpv6AndNeverResolvesHostnames() {
        assertNull(AbuseGuard.clientIp("::ffff:127.0.0.1", name -> null, env()));
        assertEquals("203.0.113.5", AbuseGuard.clientIp("::ffff:203.0.113.5", name -> null, env()));
        Map<String, String> real = env("X-Real-IP", "198.51.100.9");
        assertEquals("198.51.100.9", AbuseGuard.clientIp("::1", real::get, env("TRUST_PROXY_HEADERS", "1")));
        // 主机名与越界字面量一律不解析（否则会触发 DNS 查询）
        assertNull(AbuseGuard.parseLiteral("localhost"));
        assertNull(AbuseGuard.parseLiteral("cafe.be"));
        assertNull(AbuseGuard.parseLiteral("999.1.1.1"));
        assertNull(AbuseGuard.parseLiteral("1:2:3"));
        Map<String, String> hostname = env("X-Real-IP", "evil.example.com");
        assertNull(AbuseGuard.clientIp("127.0.0.1", hostname::get, env("TRUST_PROXY_HEADERS", "1")));
    }
}
