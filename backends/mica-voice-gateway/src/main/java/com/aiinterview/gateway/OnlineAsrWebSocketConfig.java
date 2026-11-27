package com.aiinterview.gateway;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.socket.config.annotation.EnableWebSocket;
import org.springframework.web.socket.config.annotation.WebSocketConfigurer;
import org.springframework.web.socket.config.annotation.WebSocketHandlerRegistry;
import org.springframework.web.socket.server.standard.ServletServerContainerFactoryBean;

@Configuration
@EnableWebSocket
public class OnlineAsrWebSocketConfig implements WebSocketConfigurer {

    /** 单帧上限：浏览器 100ms PCM16 帧约 3.2KB，64KB 足够且能挡住超大帧耗内存。 */
    static final int MAX_FRAME_BYTES = 64 * 1024;

    private final OnlineAsrWebSocketHandler handler;

    public OnlineAsrWebSocketConfig(OnlineAsrWebSocketHandler handler) {
        this.handler = handler;
    }

    @Override
    public void registerWebSocketHandlers(WebSocketHandlerRegistry registry) {
        // 调用方是后端进程而非浏览器，不需要跨域放行；鉴权见 GatewayHandshakeInterceptor
        registry.addHandler(handler, "/mica/voice/ws/online-asr")
            .addInterceptors(new GatewayHandshakeInterceptor(System.getenv("ASR_GATEWAY_TOKEN")));
    }

    @Bean
    public ServletServerContainerFactoryBean webSocketContainer() {
        ServletServerContainerFactoryBean container = new ServletServerContainerFactoryBean();
        container.setMaxBinaryMessageBufferSize(MAX_FRAME_BYTES);
        container.setMaxTextMessageBufferSize(8 * 1024);
        container.setMaxSessionIdleTimeout(120_000L);
        return container;
    }
}
