package com.aiinterview.server;

import org.junit.jupiter.api.Test;

import java.net.InetAddress;
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;
import java.util.function.Function;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

class SecurityPolicyTest {

    private static final Map<String, String> NO_ENV = Collections.emptyMap();

    private static Function<String, InetAddress[]> resolver(String ip) {
        return host -> {
            try {
                return new InetAddress[] {InetAddress.getByName(ip)};
            } catch (Exception e) {
                return null;
            }
        };
    }

    @Test
    void baseUrlMustBePublicHttps() {
        assertNull(SecurityPolicy.validateBaseUrl("https://api.siliconflow.cn/v1", NO_ENV, resolver("47.96.1.2")));
        assertNotNull(SecurityPolicy.validateBaseUrl("http://api.siliconflow.cn/v1", NO_ENV, resolver("47.96.1.2")));
        assertNotNull(SecurityPolicy.validateBaseUrl("https://internal/v1", NO_ENV, resolver("10.0.0.5")));
        assertNotNull(SecurityPolicy.validateBaseUrl("https://meta/v1", NO_ENV, resolver("169.254.169.254")));
        assertNotNull(SecurityPolicy.validateBaseUrl("https://loop/v1", NO_ENV, resolver("127.0.0.1")));
        assertNotNull(SecurityPolicy.validateBaseUrl("https://u:p@api.siliconflow.cn", NO_ENV, resolver("47.96.1.2")));
        assertNotNull(SecurityPolicy.validateBaseUrl("ftp://x", NO_ENV, resolver("47.96.1.2")));
        assertNotNull(SecurityPolicy.validateBaseUrl("https://nope/v1", NO_ENV, host -> null));
        assertNull(SecurityPolicy.validateBaseUrl("", NO_ENV, resolver("10.0.0.5")));
    }

    @Test
    void localModelsNeedExplicitOptIn() {
        Map<String, String> env = new HashMap<>();
        env.put("LLM_ALLOW_PRIVATE_BASE_URL", "1");
        assertNull(SecurityPolicy.validateBaseUrl("http://127.0.0.1:11434/v1", env, resolver("127.0.0.1")));
    }

    @Test
    void placeholderSecretIsRejected() {
        assertNotNull(SecurityPolicy.secretKeyProblem("replace-with-a-long-random-value"));
        assertNotNull(SecurityPolicy.secretKeyProblem("short"));
        assertNull(SecurityPolicy.secretKeyProblem("0123456789abcdef0123456789abcdef"));
        assertNull(SecurityPolicy.secretKeyProblem(""));
    }

    @Test
    void adminIsFirstUserUnlessConfigured() {
        assertTrue(SecurityPolicy.isAdmin("a@x.com", 1L, 1L, NO_ENV));
        assertFalse(SecurityPolicy.isAdmin("b@x.com", 2L, 1L, NO_ENV));
        Map<String, String> env = new HashMap<>();
        env.put("ADMIN_EMAILS", "B@x.com, c@x.com");
        assertTrue(SecurityPolicy.isAdmin("b@x.com", 2L, 1L, env));
        assertFalse(SecurityPolicy.isAdmin("a@x.com", 1L, 1L, env));
    }
}
