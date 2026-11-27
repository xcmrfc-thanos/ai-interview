package com.aiinterview.server.copilot;

import java.util.ArrayDeque;
import java.util.Deque;
import java.util.HashSet;
import java.util.Set;
import java.util.function.LongSupplier;

/**
 * 麦克风回声过滤：外放时麦克风会再录一遍面试官的声音（会议软件的声音不在浏览器回声消除范围内）。
 * 系统声音是面试官的权威来源，麦克风上与近期系统声音二元组重合度 ≥ 60% 的转写视为回声。
 * 与 Flask services/echo_filter.py 同一算法、同一阈值。
 */
public final class EchoFilter {

    private static final long WINDOW_MS = 15_000L;
    private static final int MIN_CHARS = 4;
    private static final double OVERLAP_THRESHOLD = 0.6;

    private final LongSupplier clock;
    private final Deque<long[]> finalTimes = new ArrayDeque<>();
    private final Deque<String> finalTexts = new ArrayDeque<>();
    private String partial = "";
    private long partialAt;

    public EchoFilter() {
        this(System::currentTimeMillis);
    }

    public EchoFilter(LongSupplier clock) {
        this.clock = clock;
    }

    static String normalize(String text) {
        if (text == null) {
            return "";
        }
        StringBuilder out = new StringBuilder(text.length());
        text.codePoints().filter(Character::isLetterOrDigit).map(Character::toLowerCase).forEach(out::appendCodePoint);
        return out.toString();
    }

    private static Set<String> bigrams(String text) {
        Set<String> grams = new HashSet<>();
        int[] cps = text.codePoints().toArray();
        if (cps.length == 1) {
            grams.add(text);
        }
        for (int i = 0; i + 1 < cps.length; i++) {
            grams.add(new String(cps, i, 2));
        }
        return grams;
    }

    public synchronized void recordSystem(String text, boolean isFinal) {
        String value = normalize(text);
        if (value.isEmpty()) {
            return;
        }
        long now = clock.getAsLong();
        if (isFinal) {
            finalTimes.addLast(new long[] {now});
            finalTexts.addLast(value);
            partial = "";
        } else {
            partial = value;
            partialAt = now;
        }
        while (!finalTimes.isEmpty() && now - finalTimes.peekFirst()[0] > WINDOW_MS) {
            finalTimes.removeFirst();
            finalTexts.removeFirst();
        }
    }

    public synchronized boolean isEcho(String text) {
        String value = normalize(text);
        if (value.codePointCount(0, value.length()) < MIN_CHARS) {
            return false;
        }
        long now = clock.getAsLong();
        Set<String> reference = new HashSet<>();
        java.util.Iterator<long[]> times = finalTimes.iterator();
        for (String item : finalTexts) {
            if (now - times.next()[0] <= WINDOW_MS) {
                reference.addAll(bigrams(item));
            }
        }
        if (!partial.isEmpty() && now - partialAt <= WINDOW_MS) {
            reference.addAll(bigrams(partial));
        }
        if (reference.isEmpty()) {
            return false;
        }
        Set<String> grams = bigrams(value);
        int hit = 0;
        for (String gram : grams) {
            if (reference.contains(gram)) {
                hit++;
            }
        }
        return (double) hit / grams.size() >= OVERLAP_THRESHOLD;
    }
}
