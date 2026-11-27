package com.aiinterview.server;

import com.alibaba.fastjson2.JSONObject;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.temporal.ChronoUnit;
import java.util.ArrayDeque;
import java.util.HashMap;
import java.util.Iterator;
import java.util.Locale;
import java.util.Map;
import java.util.function.BooleanSupplier;
import java.util.function.Function;
import java.util.function.LongSupplier;
import java.util.function.Supplier;
import java.util.regex.Pattern;

/**
 * 登录 / 注册防滥用与按用户的 LLM 调用配额（与 Flask utils/abuse_guard.py、FastAPI app/abuse_guard.py 同一规则）。
 * <ul>
 *   <li>登录：同一账号 + 同一来源 IP 15 分钟内失败 5 次锁定，同一 IP 15 分钟内失败 30 次锁定；
 *       锁定期间正确密码也拒绝，登录成功清零该账号 + IP 的失败计数</li>
 *   <li>注册：同一来源 IP 每小时最多成功注册 5 个账号</li>
 *   <li>LLM：每用户每分钟 LLM_USER_PER_MINUTE（默认 20）、每天 LLM_USER_DAILY_LIMIT（默认 300）次，0 = 不限；
 *       管理员不受限（只在触顶时才判断，正常路径不查库）；被拒绝的不计</li>
 *   <li>来源 IP：默认 TCP 对端；回环不计 IP 维度。TRUST_PROXY_HEADERS=1 且对端是回环 / 内网（即反代）时取 X-Real-IP</li>
 * </ul>
 * 计数在进程内存，与 SQLite 单实例部署一致；多实例需换成共享存储。
 */
public final class AbuseGuard {

    public static final long LOGIN_WINDOW_MS = 15 * 60_000L;
    public static final int LOGIN_MAX_FAILURES_PER_ACCOUNT = 5;
    public static final int LOGIN_MAX_FAILURES_PER_IP = 30;
    public static final long REGISTER_WINDOW_MS = 60 * 60_000L;
    public static final int REGISTER_MAX_PER_IP = 5;
    public static final long LLM_MINUTE_WINDOW_MS = 60_000L;
    public static final int DEFAULT_LLM_PER_MINUTE = 20;
    public static final int DEFAULT_LLM_DAILY = 300;
    static final int MAX_KEYS = 100_000;

    public static final String RATE_LIMITED = "RATE_LIMITED";
    public static final String LLM_RATE_LIMITED = "LLM_RATE_LIMITED";
    public static final String LLM_QUOTA_EXCEEDED = "LLM_QUOTA_EXCEEDED";

    /** 全进程共用实例。 */
    public static final AbuseGuard GUARD = new AbuseGuard(
        () -> System.nanoTime() / 1_000_000L, LocalDateTime::now, System::getenv);

    /** 超限结果。 */
    public static final class Limited {
        public final String errorCode;
        public final String message;
        public final long retryAfter;

        Limited(String errorCode, String message, long retryAfter) {
            this.errorCode = errorCode;
            this.message = message;
            this.retryAfter = retryAfter;
        }

        public JSONObject body() {
            return new JSONObject()
                .fluentPut("success", false)
                .fluentPut("message", message)
                .fluentPut("error_code", errorCode)
                .fluentPut("retry_after", retryAfter);
        }
    }

    /** 滑动窗口日志：每个 key 只保留最近 limit 个事件时间。 */
    static final class SlidingWindow {
        private final long windowMs;
        private final LongSupplier clock;
        private final Map<String, ArrayDeque<Long>> events = new HashMap<>();

        SlidingWindow(long windowMs, LongSupplier clock) {
            this.windowMs = windowMs;
            this.clock = clock;
        }

        synchronized long retryAfter(String key, int limit) {
            return retryAfterLocked(key, limit, clock.getAsLong());
        }

        synchronized void hit(String key, int limit) {
            appendLocked(key, limit, clock.getAsLong());
        }

        synchronized void reset(String key) {
            events.remove(key);
        }

        synchronized void clear() {
            events.clear();
        }

        private long retryAfterLocked(String key, int limit, long now) {
            ArrayDeque<Long> list = events.get(key);
            if (list == null) {
                return 0;
            }
            while (!list.isEmpty() && now - list.peekFirst() >= windowMs) {
                list.pollFirst();
            }
            if (list.isEmpty()) {
                events.remove(key);
                return 0;
            }
            if (list.size() < limit) {
                return 0;
            }
            return Math.max(1L, ceilSeconds(list.peekFirst() + windowMs - now));
        }

        private void appendLocked(String key, int limit, long now) {
            if (!events.containsKey(key) && events.size() >= MAX_KEYS) {
                Iterator<Map.Entry<String, ArrayDeque<Long>>> it = events.entrySet().iterator();
                while (it.hasNext()) {
                    ArrayDeque<Long> list = it.next().getValue();
                    if (list.isEmpty() || now - list.peekLast() >= windowMs) {
                        it.remove();
                    }
                }
                if (events.size() >= MAX_KEYS) {
                    events.clear();
                }
            }
            ArrayDeque<Long> list = events.computeIfAbsent(key, k -> new ArrayDeque<>());
            list.addLast(now);
            while (list.size() > limit) {
                list.pollFirst();
            }
        }
    }

    /** 按服务器本地日期计数，跨天归零。 */
    static final class DailyCounter {
        private final Supplier<LocalDateTime> now;
        private final Map<String, Object[]> counts = new HashMap<>();

        DailyCounter(Supplier<LocalDateTime> now) {
            this.now = now;
        }

        /** 未达上限则计一次并返回 0，否则返回距本地零点的秒数。 */
        synchronized long tryAcquire(String key, int limit) {
            LocalDateTime current = now.get();
            LocalDate today = current.toLocalDate();
            Object[] entry = counts.get(key);
            int count = entry != null && today.equals(entry[0]) ? (Integer) entry[1] : 0;
            if (count >= limit) {
                LocalDateTime midnight = today.plusDays(1).atStartOfDay();
                return Math.max(1L, ceilSeconds(ChronoUnit.MILLIS.between(current, midnight)));
            }
            if (entry == null && counts.size() >= MAX_KEYS) {
                counts.values().removeIf(value -> !today.equals(value[0]));
                if (counts.size() >= MAX_KEYS) {
                    counts.clear();
                }
            }
            counts.put(key, new Object[] {today, count + 1});
            return 0;
        }

        synchronized void clear() {
            counts.clear();
        }
    }

    private final Supplier<Map<String, String>> env;
    private final SlidingWindow loginAccount;
    private final SlidingWindow loginIp;
    private final SlidingWindow registerIp;
    private final SlidingWindow llmMinute;
    private final DailyCounter llmDaily;

    public AbuseGuard(LongSupplier clockMs, Supplier<LocalDateTime> now, Supplier<Map<String, String>> env) {
        this.env = env;
        this.loginAccount = new SlidingWindow(LOGIN_WINDOW_MS, clockMs);
        this.loginIp = new SlidingWindow(LOGIN_WINDOW_MS, clockMs);
        this.registerIp = new SlidingWindow(REGISTER_WINDOW_MS, clockMs);
        this.llmMinute = new SlidingWindow(LLM_MINUTE_WINDOW_MS, clockMs);
        this.llmDaily = new DailyCounter(now);
    }

    // ---- 登录 ----

    private static String accountKey(String email, String ip) {
        return (email == null ? "" : email.trim().toLowerCase(Locale.ROOT)) + "|" + (ip == null ? "-" : ip);
    }

    public Limited loginBlocked(String email, String ip) {
        long wait = loginAccount.retryAfter(accountKey(email, ip), LOGIN_MAX_FAILURES_PER_ACCOUNT);
        if (ip != null) {
            wait = Math.max(wait, loginIp.retryAfter(ip, LOGIN_MAX_FAILURES_PER_IP));
        }
        return wait == 0 ? null
            : new Limited(RATE_LIMITED, "登录失败次数过多，请 " + minutes(wait) + " 分钟后再试", wait);
    }

    public void loginFailed(String email, String ip) {
        loginAccount.hit(accountKey(email, ip), LOGIN_MAX_FAILURES_PER_ACCOUNT);
        if (ip != null) {
            loginIp.hit(ip, LOGIN_MAX_FAILURES_PER_IP);
        }
    }

    public void loginSucceeded(String email, String ip) {
        loginAccount.reset(accountKey(email, ip));
    }

    // ---- 注册 ----

    public Limited registerBlocked(String ip) {
        if (ip == null) {
            return null;
        }
        long wait = registerIp.retryAfter(ip, REGISTER_MAX_PER_IP);
        return wait == 0 ? null
            : new Limited(RATE_LIMITED, "注册过于频繁，请 " + minutes(wait) + " 分钟后再试", wait);
    }

    public void registerSucceeded(String ip) {
        if (ip != null) {
            registerIp.hit(ip, REGISTER_MAX_PER_IP);
        }
    }

    // ---- LLM 配额 ----

    /** 计一次 AI 操作；超限返回 Limited（管理员除外），否则 null。 */
    public Limited acquireLlm(long userId, BooleanSupplier isAdmin) {
        Map<String, String> vars = env.get();
        int perMinute = intEnv(vars, "LLM_USER_PER_MINUTE", DEFAULT_LLM_PER_MINUTE);
        int daily = intEnv(vars, "LLM_USER_DAILY_LIMIT", DEFAULT_LLM_DAILY);
        String key = String.valueOf(userId);
        if (perMinute > 0) {
            long wait = llmMinute.retryAfter(key, perMinute);
            if (wait > 0) {
                return isAdmin.getAsBoolean() ? null
                    : new Limited(LLM_RATE_LIMITED, "AI 调用过于频繁，请 " + wait + " 秒后再试", wait);
            }
        }
        if (daily > 0) {
            long wait = llmDaily.tryAcquire(key, daily);
            if (wait > 0) {
                return isAdmin.getAsBoolean() ? null
                    : new Limited(LLM_QUOTA_EXCEEDED, "今日 AI 调用次数已达上限（" + daily + " 次），请明天再试", wait);
            }
        }
        // 两项都通过才计入分钟窗口：被日配额拒绝的请求不占分钟额度
        if (perMinute > 0) {
            llmMinute.hit(key, perMinute);
        }
        return null;
    }

    public void clear() {
        loginAccount.clear();
        loginIp.clear();
        registerIp.clear();
        llmMinute.clear();
        llmDaily.clear();
    }

    // ---- 来源 IP ----

    private static final Pattern IPV4 = Pattern.compile("^\\d{1,3}(\\.\\d{1,3}){3}$");
    private static final Pattern IPV6 = Pattern.compile("^[0-9a-fA-F:.]*:[0-9a-fA-F:.]*$");

    /** 只解析 IP 字面量：主机名会触发 DNS 查询，不能交给 InetAddress.getByName。 */
    static InetAddress parseLiteral(String value) {
        if (value == null) {
            return null;
        }
        String text = value.trim();
        if (text.startsWith("/")) {
            text = text.substring(1);
        }
        if (text.startsWith("[") && text.endsWith("]")) {
            text = text.substring(1, text.length() - 1);
        }
        try {
            if (IPV4.matcher(text).matches()) {
                // 手工转字节：JDK 8 对越界的「999.1.1.1」会退回 DNS 解析
                String[] parts = text.split("\\.");
                byte[] bytes = new byte[4];
                for (int i = 0; i < 4; i++) {
                    int octet = Integer.parseInt(parts[i]);
                    if (octet > 255) {
                        return null;
                    }
                    bytes[i] = (byte) octet;
                }
                return InetAddress.getByAddress(bytes);
            }
            if (IPV6.matcher(text).matches()) {
                // 加方括号：非法字面量直接抛异常，而不是当作主机名去解析
                return InetAddress.getByName("[" + text + "]");
            }
        } catch (UnknownHostException | NumberFormatException e) {
            return null;
        }
        return null;
    }

    /** 反代所在网段：回环 + RFC 1918 + IPv6 唯一本地地址（与 Flask 口径一致）。 */
    static boolean isProxyPeer(InetAddress address) {
        if (address.isLoopbackAddress() || address.isSiteLocalAddress()) {
            return true;
        }
        byte[] bytes = address.getAddress();
        return bytes.length == 16 && (bytes[0] & 0xFE) == 0xFC;
    }

    /**
     * 用于限流的来源 IP；null = 不计 IP 维度（回环直连）。
     *
     * @param remote TCP 对端地址字面量
     * @param header 读取请求头
     */
    public static String clientIp(String remote, Function<String, String> header, Map<String, String> env) {
        InetAddress peer = parseLiteral(remote);
        if (peer == null) {
            return null;
        }
        if (truthy(env.get("TRUST_PROXY_HEADERS")) && isProxyPeer(peer)) {
            String forwarded = header.apply("X-Real-IP");
            if (forwarded == null || forwarded.trim().isEmpty()) {
                String chain = header.apply("X-Forwarded-For");
                forwarded = chain == null ? null : chain.substring(chain.lastIndexOf(',') + 1);
            }
            InetAddress real = parseLiteral(forwarded);
            if (real != null) {
                return real.isLoopbackAddress() ? null : real.getHostAddress();
            }
        }
        return peer.isLoopbackAddress() ? null : peer.getHostAddress();
    }

    private static boolean truthy(String value) {
        String v = value == null ? "" : value.trim().toLowerCase(Locale.ROOT);
        return "1".equals(v) || "true".equals(v) || "yes".equals(v) || "on".equals(v);
    }

    private static int intEnv(Map<String, String> vars, String name, int fallback) {
        String raw = vars == null ? null : vars.get(name);
        if (raw == null || raw.trim().isEmpty()) {
            return fallback;
        }
        try {
            return Math.max(0, Integer.parseInt(raw.trim()));
        } catch (NumberFormatException e) {
            return fallback;
        }
    }

    private static long ceilSeconds(long millis) {
        return (millis + 999) / 1000;
    }

    private static long minutes(long seconds) {
        return Math.max(1L, (seconds + 59) / 60);
    }
}
