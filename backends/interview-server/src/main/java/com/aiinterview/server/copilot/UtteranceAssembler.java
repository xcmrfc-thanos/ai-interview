package com.aiinterview.server.copilot;

import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;
import java.util.regex.Pattern;

/**
 * 面试官话轮边界判定（对应 Python utterance_service.py 核心规则）。
 */
public final class UtteranceAssembler {

    private static final Set<String> ACKNOWLEDGEMENTS = new HashSet<>(Arrays.asList(
        "好", "好的", "嗯", "嗯嗯", "对", "是的", "可以", "明白", "收到"
    ));
    private static final Pattern QUESTION_FEATURES = Pattern.compile(
        "[?？]$|^(请|能否|可以|说说|谈谈|介绍|解释|描述|为什么|怎么|如何|什么|哪些|是否|有没有)|"
            + "(吗|呢|么|为什么|怎么|如何|什么|哪些|是否|区别|原理|场景|经验)$|"
            + "(介绍.*(自己|个人)|自我介绍|说一下|讲一下)|"
            // 句中疑问词：「……是怎么确定的」「……有哪些考虑」以「的 / 考虑」收尾，原先识别不到
            + "(怎么|如何|为什么|为何|哪些|哪个|多少|是否|有没有|能不能|会不会).{0,20}$"
    );
    private static final Pattern QUESTION_PREFIXES = Pattern.compile(
        "^(请|能否|可以|说说|谈谈|介绍|解释|描述|为什么|怎么|如何|什么|哪些|是否|有没有)"
    );
    private static final Set<String> DIRECT_PROMPTS = new HashSet<>(Arrays.asList(
        "请介绍一下自己", "自我介绍"
    ));
    private static final int SHORT_PREFIX_LIMIT = 7;
    public static final long SILENCE_MS = 800L;

    private String partial = "";
    private String pendingText = "";
    private String lastFinal = "";
    private long lastActivityMs = 0L;
    /** 等待静音判定的 final 文本（空串 = 无）；静音兜底只处理它，不抢答 partial。 */
    private String flushable = "";

    /** 重置连接级话轮状态。 */
    public synchronized void reset() {
        partial = "";
        pendingText = "";
        lastFinal = "";
        lastActivityMs = 0L;
        flushable = "";
    }

    /** 等待静音判定的 final 文本；没有则返回 null。 */
    public synchronized String pendingFinal() {
        return flushable.isEmpty() ? null : flushable;
    }

    /**
     * 静音兜底：面试官问完就停下等回答时不会再有新转写，原逻辑要等下一条 final 才判定，
     * 这句话就永远不会完成。调用方在最后一条面试官转写后静音 {@link #SILENCE_MS} 时调用。
     */
    public synchronized UtteranceDecision flushPending(long nowMs) {
        String text = flushable;
        if (text.isEmpty()) {
            return UtteranceDecision.ignore("no_pending", "");
        }
        if (nowMs - lastActivityMs < SILENCE_MS) {
            return UtteranceDecision.ignore("not_silent_yet", text);
        }
        flushable = "";
        pendingText = "";
        partial = "";
        if (text.equals(lastFinal) || text.length() <= 2) {
            return UtteranceDecision.ignore("too_short_or_duplicate", text);
        }
        lastFinal = text;
        return UtteranceDecision.complete("silence_timeout", text);
    }

    /**
     * 处理 ASR final 转写，决定是否构成完整面试官问句。
     *
     * @param text 转写文本
     * @param speaker candidate / interviewer
     * @param nowMs 当前时间戳（毫秒）
     */
    public synchronized UtteranceDecision acceptFinal(String text, String speaker, long nowMs) {
        String normalized = normalize(text);
        if (!"interviewer".equals(speaker)) {
            return UtteranceDecision.ignore("user_speech", normalized);
        }
        if (normalized.isEmpty()) {
            return UtteranceDecision.ignore("empty_text", normalized);
        }
        if (ACKNOWLEDGEMENTS.contains(normalized)) {
            return UtteranceDecision.ignore("short_acknowledgement", normalized);
        }

        normalized = mergeWithPartial(partial, normalized);
        if (!pendingText.isEmpty()) {
            long elapsed = nowMs - lastActivityMs;
            normalized = joinSegments(pendingText, normalized);
            if (elapsed < SILENCE_MS && !normalized.matches(".*[?？]$")) {
                pendingText = normalized;
                partial = normalized;
                lastActivityMs = nowMs;
                flushable = normalized;
                return UtteranceDecision.update("awaiting_silence", normalized);
            }
            pendingText = "";
        }
        if (normalized.equals(lastFinal)) {
            return UtteranceDecision.ignore("duplicate_final", normalized);
        }
        if (isShortQuestionPrefix(normalized)) {
            pendingText = normalized;
            partial = normalized;
            lastActivityMs = nowMs;
            flushable = normalized;
            return UtteranceDecision.update("awaiting_context", normalized);
        }
        if (QUESTION_FEATURES.matcher(normalized).find()) {
            lastFinal = normalized;
            partial = "";
            flushable = "";
            return UtteranceDecision.complete("question_feature", normalized);
        }
        long activity = lastActivityMs == 0L ? nowMs : lastActivityMs;
        if (nowMs - activity >= SILENCE_MS) {
            lastFinal = normalized;
            partial = "";
            flushable = "";
            return UtteranceDecision.complete("silence_boundary", normalized);
        }
        partial = normalized;
        lastActivityMs = activity;
        flushable = normalized;
        return UtteranceDecision.update("awaiting_silence", normalized);
    }

    private static String normalize(String text) {
        if (text == null) {
            return "";
        }
        return text.replaceAll("\\s+", " ").trim();
    }

    private static boolean isShortQuestionPrefix(String text) {
        return !DIRECT_PROMPTS.contains(text)
            && text.length() <= SHORT_PREFIX_LIMIT
            && QUESTION_PREFIXES.matcher(text).find()
            && !text.matches(".*[?？]$");
    }

    private static String joinSegments(String first, String second) {
        if (first.isEmpty()) {
            return second;
        }
        if (second.isEmpty()) {
            return first;
        }
        if (first.endsWith(second)) {
            return first;
        }
        if (second.startsWith(first)) {
            return second;
        }
        boolean needsSpace = first.endsWith(" ") || (Character.isLetterOrDigit(first.charAt(first.length() - 1))
            && Character.isLetterOrDigit(second.charAt(0)));
        return needsSpace ? first + " " + second : first + second;
    }

    private static String mergeWithPartial(String partialText, String finalText) {
        String left = normalize(partialText);
        String right = normalize(finalText);
        if (left.isEmpty()) {
            return right;
        }
        if (right.isEmpty()) {
            return left;
        }
        if (left.endsWith(right)) {
            return left;
        }
        if (right.startsWith(left)) {
            return right;
        }
        return right;
    }
}
