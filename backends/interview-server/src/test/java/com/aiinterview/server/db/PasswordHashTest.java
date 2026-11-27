package com.aiinterview.server.db;

import org.bouncycastle.crypto.generators.SCrypt;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.Base64;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** 与 Flask（werkzeug）共用 users 表：双方生成的哈希必须互相可验。向量由 werkzeug 3.1 generate_password_hash 生成。 */
class PasswordHashTest {

    private static final String PASSWORD = "Demo12345!";
    private static final String WERKZEUG_SCRYPT =
        "scrypt:32768:8:1$HxShpOTJ9JRzmDeD$c2d3af9066881619478596652a7e41851901d036b72d3deab7bff23355f36a594e"
            + "07652cf1866cdc72cdadd613a5077538421a097a2eb422db72921a34345306";
    private static final String WERKZEUG_PBKDF2 =
        "pbkdf2:sha256:600000$BxpS3DpAaMMPzE2i$204b79ae888ffa187742eec94b71d8ec2a11a9de688329518fb3030a8b2610d5";

    @Test
    void verifiesHashesWrittenByFlask() {
        assertTrue(PasswordHash.verify(WERKZEUG_SCRYPT, PASSWORD));
        assertFalse(PasswordHash.verify(WERKZEUG_SCRYPT, "wrong-password"));
        assertTrue(PasswordHash.verify(WERKZEUG_PBKDF2, PASSWORD));
        assertFalse(PasswordHash.verify(WERKZEUG_PBKDF2, "wrong-password"));
        assertFalse(PasswordHash.needsUpgrade(WERKZEUG_SCRYPT));
        assertFalse(PasswordHash.needsUpgrade(WERKZEUG_PBKDF2));
    }

    @Test
    void generatesWerkzeugFormat() {
        String hash = PasswordHash.hash(PASSWORD);
        assertTrue(hash.matches("scrypt:32768:8:1\\$[A-Za-z0-9]{16}\\$[0-9a-f]{128}"), hash);
        assertTrue(PasswordHash.verify(hash, PASSWORD));
        assertFalse(PasswordHash.needsUpgrade(hash));
    }

    @Test
    void legacyBase64HashesStillVerifyAndAreUpgraded() {
        // 修复前 Java 写入的格式：盐与哈希均为 Base64，werkzeug 无法验证 → 登录成功后需升级
        byte[] salt = "0123456789abcdef".getBytes(StandardCharsets.UTF_8);
        byte[] digest = SCrypt.generate(PASSWORD.getBytes(StandardCharsets.UTF_8), salt, 32768, 8, 1, 32);
        String legacy = "scrypt:32768:8:1$" + Base64.getEncoder().encodeToString(salt)
            + "$" + Base64.getEncoder().encodeToString(digest);
        assertTrue(PasswordHash.verify(legacy, PASSWORD));
        assertFalse(PasswordHash.verify(legacy, "wrong-password"));
        assertTrue(PasswordHash.needsUpgrade(legacy));
    }

    @Test
    void plaintextLegacyPasswordsVerifyAndNeedUpgrade() {
        assertTrue(PasswordHash.verify("plain-secret", "plain-secret"));
        assertTrue(PasswordHash.needsUpgrade("plain-secret"));
        assertFalse(PasswordHash.verify(null, PASSWORD));
    }
}
