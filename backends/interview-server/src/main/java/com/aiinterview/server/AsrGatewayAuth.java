package com.aiinterview.server;

import java.net.InetSocketAddress;
import java.security.MessageDigest;
import java.nio.charset.StandardCharsets;
import java.util.Map;

/**
 * ASR 网关 WebSocket 鉴权（Java 进程内网关与 mica-voice-gateway 同规则）：
 * 配置了 ASR_GATEWAY_TOKEN 时必须携带一致的 ?token=；未配置时只接受本机连接。
 */
public final class AsrGatewayAuth {

    private AsrGatewayAuth() {
    }

    public static boolean allowed(String token, InetSocketAddress remote, Map<String, String> env) {
        String expected = env.getOrDefault("ASR_GATEWAY_TOKEN", "").trim();
        if (!expected.isEmpty()) {
            return token != null && MessageDigest.isEqual(
                expected.getBytes(StandardCharsets.UTF_8), token.trim().getBytes(StandardCharsets.UTF_8));
        }
        return remote != null && remote.getAddress() != null && remote.getAddress().isLoopbackAddress();
    }
}
