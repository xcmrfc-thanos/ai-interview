package com.aiinterview.server;

import org.junit.jupiter.api.Test;

import java.net.InetSocketAddress;
import java.util.Collections;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class AsrGatewayAuthTest {

    private static final InetSocketAddress LOCAL = new InetSocketAddress("127.0.0.1", 50000);
    private static final InetSocketAddress REMOTE = new InetSocketAddress("8.8.8.8", 50000);

    @Test
    void withoutTokenOnlyLoopbackIsAllowed() {
        Map<String, String> env = Collections.emptyMap();
        assertTrue(AsrGatewayAuth.allowed(null, LOCAL, env));
        assertFalse(AsrGatewayAuth.allowed(null, REMOTE, env));
    }

    @Test
    void configuredTokenMustMatch() {
        Map<String, String> env = Collections.singletonMap("ASR_GATEWAY_TOKEN", "s3cret");
        assertTrue(AsrGatewayAuth.allowed("s3cret", REMOTE, env));
        assertFalse(AsrGatewayAuth.allowed("wrong", LOCAL, env));
        assertFalse(AsrGatewayAuth.allowed(null, LOCAL, env));
    }
}
