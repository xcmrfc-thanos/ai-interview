package com.aiinterview.server;

import java.net.InetAddress;
import java.net.URI;
import java.net.UnknownHostException;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.function.Function;
import java.util.stream.Collectors;

/**
 * 跨后端一致的安全策略（与 Flask utils/security_policy.py、FastAPI app/security.py 同规则）：
 * <ol>
 *   <li>管理员：ADMIN_EMAILS 中的账号；未配置时为最早注册的账号（user_id 最小）。只有管理员能改全站共用的 LLM 配置</li>
 *   <li>LLM base_url：只允许 https，主机解析地址不得是内网 / 回环 / 链路本地 / 云元数据；
 *       本地模型需 LLM_ALLOW_PRIVATE_BASE_URL=1</li>
 *   <li>APP_SECRET_KEY 不得是示例占位值或过短</li>
 * </ol>
 */
public final class SecurityPolicy {

    private static final Set<String> PLACEHOLDER_SECRETS = new HashSet<>(Arrays.asList(
        "replace-with-a-long-random-value", "changeme", "secret", "dev", "test"));
    private static final int MIN_SECRET_LENGTH = 16;

    private SecurityPolicy() {
    }

    public static boolean allowPrivateBaseUrl(Map<String, String> env) {
        String value = env.getOrDefault("LLM_ALLOW_PRIVATE_BASE_URL", "").trim().toLowerCase(Locale.ROOT);
        return "1".equals(value) || "true".equals(value) || "yes".equals(value) || "on".equals(value);
    }

    /** 校验通过返回 null，否则返回中文错误信息。 */
    public static String validateBaseUrl(String value, Map<String, String> env,
                                         Function<String, InetAddress[]> resolver) {
        if (value == null || value.trim().isEmpty()) {
            return null;
        }
        URI uri;
        try {
            uri = URI.create(value.trim());
        } catch (IllegalArgumentException e) {
            return "Base URL 必须是完整的 http(s):// 地址";
        }
        String scheme = uri.getScheme() == null ? "" : uri.getScheme().toLowerCase(Locale.ROOT);
        if (!("https".equals(scheme) || "http".equals(scheme)) || uri.getHost() == null) {
            return "Base URL 必须是完整的 http(s):// 地址";
        }
        if (uri.getUserInfo() != null) {
            return "Base URL 不能包含账号密码";
        }
        boolean allowPrivate = allowPrivateBaseUrl(env);
        if ("http".equals(scheme) && !allowPrivate) {
            return "Base URL 必须使用 https（本地模型请在 .env 设置 LLM_ALLOW_PRIVATE_BASE_URL=1）";
        }
        if (allowPrivate) {
            return null;
        }
        InetAddress[] addresses = resolver.apply(uri.getHost());
        if (addresses == null || addresses.length == 0) {
            return "Base URL 的主机名无法解析";
        }
        for (InetAddress address : addresses) {
            if (isPrivate(address)) {
                return "Base URL 不能指向内网、回环或元数据地址";
            }
        }
        return null;
    }

    public static String validateBaseUrl(String value, Map<String, String> env) {
        return validateBaseUrl(value, env, host -> {
            try {
                return InetAddress.getAllByName(host);
            } catch (UnknownHostException e) {
                return null;
            }
        });
    }

    static boolean isPrivate(InetAddress address) {
        if (address.isLoopbackAddress() || address.isSiteLocalAddress() || address.isLinkLocalAddress()
            || address.isAnyLocalAddress() || address.isMulticastAddress()) {
            return true;
        }
        byte[] b = address.getAddress();
        if (b.length == 4) {
            int first = b[0] & 0xFF;
            int second = b[1] & 0xFF;
            // 100.64/10（运营商 NAT）与 0/8；169.254 已由 isLinkLocalAddress 覆盖
            return (first == 100 && second >= 64 && second <= 127) || first == 0;
        }
        // IPv6 唯一本地地址 fc00::/7
        return (b[0] & 0xFE) == 0xFC;
    }

    /** APP_SECRET_KEY 不安全时返回原因，否则 null（未配置也返回 null，由调用方决定）。 */
    public static String secretKeyProblem(String secret) {
        String value = secret == null ? "" : secret.trim();
        if (value.isEmpty()) {
            return null;
        }
        if (PLACEHOLDER_SECRETS.contains(value.toLowerCase(Locale.ROOT))) {
            return "APP_SECRET_KEY 仍是示例占位值";
        }
        if (value.length() < MIN_SECRET_LENGTH) {
            return "APP_SECRET_KEY 过短（至少 " + MIN_SECRET_LENGTH + " 个字符）";
        }
        return null;
    }

    public static Set<String> adminEmails(Map<String, String> env) {
        return Arrays.stream(env.getOrDefault("ADMIN_EMAILS", "").split(","))
            .map(s -> s.trim().toLowerCase(Locale.ROOT))
            .filter(s -> !s.isEmpty())
            .collect(Collectors.toSet());
    }

    /**
     * 是否管理员。
     *
     * @param email      当前用户邮箱
     * @param userId     当前用户 id
     * @param firstUserId 最早注册用户的 id（未配置 ADMIN_EMAILS 时使用）
     */
    public static boolean isAdmin(String email, long userId, Long firstUserId, Map<String, String> env) {
        Set<String> configured = adminEmails(env);
        if (!configured.isEmpty()) {
            return email != null && configured.contains(email.toLowerCase(Locale.ROOT));
        }
        return firstUserId != null && firstUserId == userId;
    }
}
