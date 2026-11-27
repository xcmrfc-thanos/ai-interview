package com.aiinterview.gateway;

import org.junit.jupiter.api.Test;

import java.net.InetSocketAddress;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class GatewayHandshakeInterceptorTest {

    private static final InetSocketAddress LOCAL = new InetSocketAddress("127.0.0.1", 50000);
    private static final InetSocketAddress REMOTE = new InetSocketAddress("8.8.8.8", 50000);

    @Test
    void withoutTokenOnlyLoopbackIsAllowed() {
        assertTrue(GatewayHandshakeInterceptor.allowed("", null, LOCAL));
        assertFalse(GatewayHandshakeInterceptor.allowed("", null, REMOTE));
    }

    @Test
    void configuredTokenMustMatch() {
        assertTrue(GatewayHandshakeInterceptor.allowed("s3cret", "s3cret", REMOTE));
        assertFalse(GatewayHandshakeInterceptor.allowed("s3cret", "nope", LOCAL));
        assertFalse(GatewayHandshakeInterceptor.allowed("s3cret", null, LOCAL));
    }
}
