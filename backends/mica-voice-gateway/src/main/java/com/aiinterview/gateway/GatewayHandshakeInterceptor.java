package com.aiinterview.gateway;

import org.springframework.http.HttpStatus;
import org.springframework.http.server.ServerHttpRequest;
import org.springframework.http.server.ServerHttpResponse;
import org.springframework.web.socket.WebSocketHandler;
import org.springframework.web.socket.server.HandshakeInterceptor;
import org.springframework.web.util.UriComponentsBuilder;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Map;

/**
 * 网关握手鉴权（与 interview-server AsrGatewayAuth 同规则）：
 * 配置 ASR_GATEWAY_TOKEN 时必须携带一致的 ?token=；未配置时只接受本机连接。
 * 网关是后端内部依赖（前端从不直连），ASR 解码很耗 CPU，不能对外匿名开放。
 */
public class GatewayHandshakeInterceptor implements HandshakeInterceptor {

    private final String expectedToken;

    public GatewayHandshakeInterceptor(String expectedToken) {
        this.expectedToken = expectedToken == null ? "" : expectedToken.trim();
    }

    static boolean allowed(String expected, String token, InetSocketAddress remote) {
        if (!expected.isEmpty()) {
            return token != null && MessageDigest.isEqual(
                expected.getBytes(StandardCharsets.UTF_8), token.trim().getBytes(StandardCharsets.UTF_8));
        }
        return remote != null && remote.getAddress() != null && remote.getAddress().isLoopbackAddress();
    }

    @Override
    public boolean beforeHandshake(ServerHttpRequest request, ServerHttpResponse response,
                                   WebSocketHandler wsHandler, Map<String, Object> attributes) {
        String token = UriComponentsBuilder.fromUri(request.getURI()).build().getQueryParams().getFirst("token");
        if (allowed(expectedToken, token, request.getRemoteAddress())) {
            return true;
        }
        response.setStatusCode(HttpStatus.UNAUTHORIZED);
        return false;
    }

    @Override
    public void afterHandshake(ServerHttpRequest request, ServerHttpResponse response,
                               WebSocketHandler wsHandler, Exception exception) {
    }
}
