package com.aiinterview.server.svc;

import tech.smartboot.feat.ai.FeatAI;
import tech.smartboot.feat.ai.chat.ChatModel;
import tech.smartboot.feat.ai.chat.ChatStreamListener;
import tech.smartboot.feat.ai.chat.entity.ChatResponse;
import tech.smartboot.feat.ai.chat.entity.Message;

import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.TimeUnit;
import java.lang.reflect.Field;

/** 统一 LLM 客户端：非流式聚合调用（对应 Python utils/llm_client.py）。 */
public final class Llm {

    private static final org.slf4j.Logger log = org.slf4j.LoggerFactory.getLogger(Llm.class);
    /** Message.text 字段反射缓存：避免每条消息每次请求重复 getDeclaredField + setAccessible。 */
    private static final Map<Class<?>, Field> TEXT_FIELD_CACHE = new ConcurrentHashMap<>();

    private final long timeoutSeconds;
    /** 配置提供器；测试注入固定 ChatModel 时为 null。 */
    private final LlmConfigProvider provider;
    /** 测试注入的固定 ChatModel（不走 provider）。 */
    private final ChatModel fixedChatModel;
    private volatile ChatModel chatModel;
    private volatile String chatBaseUrl;
    private volatile String chatModelName;
    private volatile String chatApiKey;
    /** 实时回答专用：使用 Copilot 快模型，并在请求体里设置 temperature 与 max_tokens。 */
    private final boolean copilot;

    /** 要点 + 参考回答约 300–600 字，900 tokens 留足余量又能截住失控的长输出（与 Flask 一致）。 */
    static final int COPILOT_MAX_TOKENS = 900;
    static final double COPILOT_TEMPERATURE = 0.3;

    /** 实时 Copilot 回答用的 Llm：原实现一直用主模型，配置的快模型只用于展示。 */
    public static Llm forCopilot() {
        return new Llm(LlmConfigProvider.instance(), llmTimeoutFromEnv(), true);
    }

    /** 生产构造：配置来自 LlmConfigProvider（env + llm_config 表，保存后立即生效）。 */
    public Llm() {
        this(LlmConfigProvider.instance(), llmTimeoutFromEnv());
    }

    public Llm(LlmConfigProvider provider, long timeoutSeconds) {
        this(provider, timeoutSeconds, false);
    }

    Llm(LlmConfigProvider provider, long timeoutSeconds, boolean copilot) {
        this.provider = provider;
        this.timeoutSeconds = timeoutSeconds;
        this.fixedChatModel = null;
        this.copilot = copilot;
    }

    /** 测试注入 mock ChatModel 与超时（AnswerServiceTest / CopilotWsControlTest 使用）。 */
    public Llm(ChatModel chatModel, long timeoutSeconds) {
        this.provider = null;
        this.fixedChatModel = chatModel;
        this.timeoutSeconds = timeoutSeconds;
        this.copilot = false;
    }

    /** 当前调用应使用的模型名（包内可见，供测试验证）。 */
    String modelFor(EffectiveConfig cfg) {
        return copilot && cfg.copilotModel != null && !cfg.copilotModel.trim().isEmpty() ? cfg.copilotModel : cfg.model;
    }

    private static long llmTimeoutFromEnv() {
        try {
            return Math.max(5, Math.min(Long.parseLong(System.getenv("LLM_TIMEOUT_SECONDS")), 120));
        } catch (Exception e) {
            return 45;
        }
    }

    /** 解析当前生效的 ChatModel：配置变化时重建（包内可见，供 LlmTest 验证）。 */
    ChatModel resolveChatModel() {
        if (fixedChatModel != null) {
            return fixedChatModel;
        }
        EffectiveConfig cfg = provider.effective();
        String modelName = modelFor(cfg);
        ChatModel current = chatModel;
        if (current != null && chatBaseUrl != null && chatModelName != null
            && chatBaseUrl.equals(cfg.baseUrl) && chatModelName.equals(modelName)
            && Objects.equals(chatApiKey, cfg.apiKey)) {
            return current;
        }
        ChatModel created = FeatAI.chatModel(opts -> {
            opts.baseUrl(cfg.baseUrl).model(modelName).apiKey(cfg.apiKey);
            if (copilot) {
                // feat-ai 的 chatStream 不接收 temperature 参数（调用方传的值原本被丢弃），经请求体透传
                opts.extraBody(body -> {
                    body.put("temperature", COPILOT_TEMPERATURE);
                    body.put("max_tokens", COPILOT_MAX_TOKENS);
                });
            }
        });
        chatModel = created;
        chatBaseUrl = cfg.baseUrl;
        chatModelName = modelName;
        chatApiKey = cfg.apiKey;
        return created;
    }

    /** 非流式对话，返回完整文本；超时抛 TimeoutException。
     *  注意限制：feat ChatModel.chatStream 返回 void 无可取消句柄，超时后底层 HTTP 连接可能仍在跑，
     *  这里只保证回调结果被丢弃（settled 标记）与调用方不被阻塞。 */
    public String chat(List<Message> messages, double temperature) throws Exception {
        // 记录请求开始时间
        long startTime = System.currentTimeMillis();
        
        // 打印请求日志（截断到500字）
        String requestLog = messagesToString(messages);
        log.info("【LLM请求】消息数:{}, 总字数:{}", messages.size(), requestLog.length());
        
        StringBuilder builder = new StringBuilder();
        CompletableFuture<Void> done = new CompletableFuture<>();
        final java.util.concurrent.atomic.AtomicBoolean settled = new java.util.concurrent.atomic.AtomicBoolean(false);
        resolveChatModel().chatStream(messages, null, new ChatStreamListener() {
            @Override
            public void onStreamResponse(String content) {
                if (!settled.get()) {
                    builder.append(content);
                }
            }

            @Override
            public void onCompletion(ChatResponse chatResponse) {
                if (!settled.get()) {
                    settled.set(true);
                    long elapsed = System.currentTimeMillis() - startTime;
                    String response = builder.toString();
                    // 尝试获取 token 使用量（兼容不同版本 API）
                    String tokenInfo = "";
                    try {
                        Object usage = chatResponse.getUsage();
                        if (usage != null) {
                            Object promptTokens = usage.getClass().getMethod("getPromptTokens").invoke(usage);
                            Object completionTokens = usage.getClass().getMethod("getCompletionTokens").invoke(usage);
                            tokenInfo = String.format(", 输入Token:%s, 输出Token:%s", promptTokens, completionTokens);
                        }
                    } catch (Exception ignored) {}
                    log.info("【LLM响应】延迟:{}ms{} 字数:{}", elapsed, tokenInfo, response.length());
                    done.complete(null);
                }
            }

            @Override
            public void onError(Throwable throwable) {
                if (!settled.get()) {
                    settled.set(true);
                    long elapsed = System.currentTimeMillis() - startTime;
                    log.error("【LLM错误】延迟:{}ms, 错误:{}", elapsed, throwable.getMessage());
                    done.completeExceptionally(throwable);
                }
            }
        });
        try {
            done.get(timeoutSeconds, TimeUnit.SECONDS);
        } catch (java.util.concurrent.TimeoutException e) {
            settled.set(true);
            log.warn("LLM 调用超时（{} 秒），丢弃迟到回调", timeoutSeconds);
            throw e;
        } catch (InterruptedException e) {
            settled.set(true);
            Thread.currentThread().interrupt();
            throw e;
        }
        return builder.toString();
    }

    /**
     * 流式对话：每个 token/chunk 回调 onChunk，完成后返回聚合文本。
     */
    public void streamChat(java.util.List<Message> messages, double temperature, java.util.function.Consumer<String> onChunk)
        throws Exception {
        long startTime = System.currentTimeMillis();
        String requestLog = messagesToString(messages);
        log.info("【LLM流式请求】消息数:{}, 总字数:{}", messages.size(), requestLog.length());

        StringBuilder builder = new StringBuilder();
        CompletableFuture<Void> done = new CompletableFuture<>();
        final java.util.concurrent.atomic.AtomicBoolean settled = new java.util.concurrent.atomic.AtomicBoolean(false);
        resolveChatModel().chatStream(messages, null, new ChatStreamListener() {
            @Override
            public void onStreamResponse(String content) {
                if (!settled.get() && content != null && !content.isEmpty()) {
                    builder.append(content);
                    onChunk.accept(content);
                }
            }

            @Override
            public void onCompletion(ChatResponse chatResponse) {
                if (!settled.get()) {
                    settled.set(true);
                    long elapsed = System.currentTimeMillis() - startTime;
                    log.info("【LLM流式响应】延迟:{}ms 聚合字数:{}", elapsed, builder.length());
                    done.complete(null);
                }
            }

            @Override
            public void onError(Throwable throwable) {
                if (!settled.get()) {
                    settled.set(true);
                    log.error("【LLM流式错误】延迟:{}ms, 错误:{}", System.currentTimeMillis() - startTime, throwable.getMessage());
                    done.completeExceptionally(throwable);
                }
            }
        });
        try {
            done.get(timeoutSeconds, TimeUnit.SECONDS);
        } catch (java.util.concurrent.TimeoutException e) {
            settled.set(true);
            log.warn("LLM 流式调用超时（{} 秒），丢弃迟到回调", timeoutSeconds);
            throw e;
        } catch (InterruptedException e) {
            settled.set(true);
            Thread.currentThread().interrupt();
            throw e;
        }
    }

    public String chat(java.util.List<Message> messages) throws Exception {
        return chat(messages, 0.7);
    }

    /** 将消息列表转为字符串 */
    private String messagesToString(List<Message> messages) {
        if (messages == null || messages.isEmpty()) {
            return "[]";
        }
        StringBuilder sb = new StringBuilder("[");
        for (int i = 0; i < messages.size(); i++) {
            Message msg = messages.get(i);
            String content = getMessageContent(msg);
            sb.append("{role:").append(msg.getRole())
              .append(", content:").append(truncate(content, 200));
            if (i < messages.size() - 1) {
                sb.append("}, ");
            } else {
                sb.append("}");
            }
        }
        return sb.append("]").toString();
    }

    /** 兼容方式获取 Message 内容（text 字段反射结果按类缓存）。 */
    private String getMessageContent(Message msg) {
        try {
            Field field = TEXT_FIELD_CACHE.computeIfAbsent(msg.getClass(), c -> {
                try {
                    return c.getDeclaredField("text");
                } catch (NoSuchFieldException e) {
                    return null;
                }
            });
            if (field != null) {
                field.setAccessible(true);
                Object val = field.get(msg);
                return val != null ? val.toString() : "";
            }
        } catch (Exception ignored) {
            // 走 getter 兜底
        }
        try {
            java.lang.reflect.Method method = msg.getClass().getMethod("getText");
            Object val = method.invoke(msg);
            return val != null ? val.toString() : "";
        } catch (Exception e2) {
            return "[无法获取内容]";
        }
    }

    /** 字符串截断，超过maxLen则返回前maxLen字+省略号 */
    private String truncate(String str, int maxLen) {
        if (str == null) return "null";
        if (str.length() <= maxLen) return str;
        return str.substring(0, maxLen) + "...(共" + str.length() + "字)";
    }
}
