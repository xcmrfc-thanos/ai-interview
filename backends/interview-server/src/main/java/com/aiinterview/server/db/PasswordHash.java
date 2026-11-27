package com.aiinterview.server.db;

import org.bouncycastle.crypto.generators.SCrypt;

import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;

/**
 * 与 werkzeug（Flask 端 generate_password_hash / check_password_hash）逐字节兼容的密码哈希。
 * 两个后端共用同一张 users 表，任一端注册的账号必须能在另一端登录。
 * <ul>
 *   <li>scrypt：{@code scrypt:N:r:p$<盐原文>$<hex 摘要>}；盐按 UTF-8 原文参与计算，摘要长度 64 字节</li>
 *   <li>pbkdf2：{@code pbkdf2:sha256:<迭代次数>$<盐原文>$<hex 摘要>}</li>
 *   <li>兼容旧格式（修复前本类写入的 Base64 盐 + Base64 摘要）与明文：可验证，登录成功后升级</li>
 * </ul>
 */
public final class PasswordHash {

    private static final int SCRYPT_N = 32768;
    private static final int SCRYPT_R = 8;
    private static final int SCRYPT_P = 1;
    /** werkzeug 用 hashlib.scrypt 默认 dklen=64。 */
    private static final int SCRYPT_LEN = 64;
    private static final String PREFIX = "scrypt:" + SCRYPT_N + ":" + SCRYPT_R + ":" + SCRYPT_P + "$";
    /** werkzeug gen_salt 的字母表：ascii_letters + digits，长度 16。 */
    private static final String SALT_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789";
    private static final int SALT_LENGTH = 16;
    private static final SecureRandom RANDOM = new SecureRandom();

    private PasswordHash() {
    }

    /** 需要在下次登录成功后重写哈希：明文、未知格式、或修复前的 Base64 旧格式（Flask 端无法验证）。 */
    public static boolean needsUpgrade(String stored) {
        Parsed parsed = Parsed.of(stored);
        return parsed == null || !parsed.hexDigest;
    }

    /** 验证密码：werkzeug scrypt / pbkdf2、旧 Base64 scrypt、明文。 */
    public static boolean verify(String stored, String provided) {
        if (stored == null || provided == null) {
            return false;
        }
        Parsed parsed = Parsed.of(stored);
        if (parsed == null) {
            // 非哈希格式：历史明文口令
            return constantTimeEquals(stored, provided);
        }
        try {
            byte[] actual = parsed.derive(provided, parsed.expected.length);
            return actual != null && MessageDigest.isEqual(parsed.expected, actual);
        } catch (GeneralSecurityException | IllegalArgumentException e) {
            return false;
        }
    }

    /** 生成 werkzeug 默认格式的 scrypt 哈希（Flask 端 check_password_hash 可直接验证）。 */
    public static String hash(String password) {
        StringBuilder salt = new StringBuilder(SALT_LENGTH);
        for (int i = 0; i < SALT_LENGTH; i++) {
            salt.append(SALT_CHARS.charAt(RANDOM.nextInt(SALT_CHARS.length())));
        }
        byte[] digest = SCrypt.generate(
            password.getBytes(StandardCharsets.UTF_8), salt.toString().getBytes(StandardCharsets.UTF_8),
            SCRYPT_N, SCRYPT_R, SCRYPT_P, SCRYPT_LEN);
        return PREFIX + salt + "$" + toHex(digest);
    }

    private static boolean constantTimeEquals(String a, String b) {
        return MessageDigest.isEqual(a.getBytes(StandardCharsets.UTF_8), b.getBytes(StandardCharsets.UTF_8));
    }

    private static String toHex(byte[] bytes) {
        StringBuilder out = new StringBuilder(bytes.length * 2);
        for (byte b : bytes) {
            out.append(Character.forDigit((b >> 4) & 0xF, 16)).append(Character.forDigit(b & 0xF, 16));
        }
        return out.toString();
    }

    private static byte[] fromHex(String hex) {
        byte[] out = new byte[hex.length() / 2];
        for (int i = 0; i < out.length; i++) {
            out[i] = (byte) Integer.parseInt(hex.substring(i * 2, i * 2 + 2), 16);
        }
        return out;
    }

    /** 拆解 {@code method$salt$digest}；无法识别的格式返回 null。 */
    private static final class Parsed {
        final String method;
        final byte[] salt;
        final byte[] expected;
        final boolean hexDigest;

        private Parsed(String method, byte[] salt, byte[] expected, boolean hexDigest) {
            this.method = method;
            this.salt = salt;
            this.expected = expected;
            this.hexDigest = hexDigest;
        }

        static Parsed of(String stored) {
            if (stored == null || !(stored.startsWith("scrypt:") || stored.startsWith("pbkdf2:"))) {
                return null;
            }
            String[] parts = stored.split("\\$", -1);
            if (parts.length != 3 || parts[1].isEmpty() || parts[2].isEmpty()) {
                return null;
            }
            String digest = parts[2];
            boolean hex = digest.length() % 2 == 0 && digest.matches("[0-9a-f]+");
            try {
                if (hex) {
                    return new Parsed(parts[0], parts[1].getBytes(StandardCharsets.UTF_8), fromHex(digest), true);
                }
                if (parts[0].startsWith("scrypt:")) {
                    // 修复前的 Java 旧格式：盐与摘要都是 Base64
                    return new Parsed(parts[0], Base64.getDecoder().decode(parts[1]),
                        Base64.getDecoder().decode(digest), false);
                }
            } catch (IllegalArgumentException e) {
                return null;
            }
            return null;
        }

        byte[] derive(String password, int length) throws GeneralSecurityException {
            String[] params = method.split(":");
            byte[] pw = password.getBytes(StandardCharsets.UTF_8);
            if ("scrypt".equals(params[0]) && params.length == 4) {
                return SCrypt.generate(pw, salt, Integer.parseInt(params[1]), Integer.parseInt(params[2]),
                    Integer.parseInt(params[3]), length);
            }
            if ("pbkdf2".equals(params[0]) && params.length == 3) {
                String algorithm = "PBKDF2WithHmac" + params[1].toUpperCase(); // sha256 → PBKDF2WithHmacSHA256
                SecretKeyFactory factory = SecretKeyFactory.getInstance(algorithm);
                PBEKeySpec spec = new PBEKeySpec(password.toCharArray(), salt, Integer.parseInt(params[2]), length * 8);
                return factory.generateSecret(spec).getEncoded();
            }
            return null;
        }
    }
}
