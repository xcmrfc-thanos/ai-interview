package com.aiinterview.server.web;

import com.aiinterview.server.AbuseGuard;
import com.aiinterview.server.db.MyBatis;
import com.aiinterview.server.db.PasswordHash;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.mockito.ArgumentCaptor;
import tech.smartboot.feat.core.common.HttpStatus;
import tech.smartboot.feat.core.server.HttpRequest;
import tech.smartboot.feat.core.server.HttpResponse;

import java.net.URLDecoder;
import java.net.InetSocketAddress;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.Statement;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.atLeastOnce;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

/** 登录锁定的路由级行为：失败 5 次后正确密码也返回 429 + Retry-After，换来源 IP 不受影响。 */
class AuthRoutesRateLimitTest {

    @TempDir
    Path tempDir;

    @BeforeEach
    void setUp() throws Exception {
        AbuseGuard.GUARD.clear();
        String db = tempDir.resolve("test.db").toString();
        try (Connection conn = DriverManager.getConnection("jdbc:sqlite:" + db);
             Statement st = conn.createStatement()) {
            st.execute("CREATE TABLE users (user_id INTEGER PRIMARY KEY AUTOINCREMENT, password TEXT, email TEXT, "
                + "role TEXT, created_at DATETIME, updated_at DATETIME)");
            st.execute("CREATE TABLE applicants (applicant_id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, "
                + "full_name TEXT)");
            try (PreparedStatement insert = conn.prepareStatement(
                "INSERT INTO users (password, email, role) VALUES (?, 'lock@example.com', 'applicant')")) {
                insert.setString(1, PasswordHash.hash("Pass-1234"));
                insert.executeUpdate();
            }
            st.execute("INSERT INTO applicants (user_id, full_name) VALUES (1, '测试')");
        }
        MyBatis.init(db);
    }

    @AfterEach
    void tearDown() {
        AbuseGuard.GUARD.clear();
        MyBatis.shutdown();
    }

    /** 表单登录（非 JSON）：feat 的 BodyInputStream 无法脱离连接构造，JSON 体路径改由 limitedWrites429 覆盖响应格式。 */
    private static HttpRequest loginRequest(String password, String remoteIp) {
        HttpRequest request = mock(HttpRequest.class);
        when(request.getParameter("email")).thenReturn("lock@example.com");
        when(request.getParameter("password")).thenReturn(password);
        when(request.getRemoteAddress()).thenReturn(new InetSocketAddress(remoteIp, 50000));
        return request;
    }

    private static String location(HttpResponse response) throws Throwable {
        ArgumentCaptor<String> value = ArgumentCaptor.forClass(String.class);
        verify(response, atLeastOnce()).setHeader(org.mockito.ArgumentMatchers.eq("Location"), value.capture());
        return URLDecoder.decode(value.getValue(), "UTF-8");
    }

    @Test
    void locksAfterFiveFailuresEvenForCorrectPassword() throws Throwable {
        for (int i = 0; i < AbuseGuard.LOGIN_MAX_FAILURES_PER_ACCOUNT; i++) {
            HttpResponse wrong = mock(HttpResponse.class);
            AuthRoutes.handleLogin(loginRequest("bad", "203.0.113.5"), wrong);
            assertTrue(location(wrong).contains("邮箱或密码错误"));
        }

        HttpResponse locked = mock(HttpResponse.class);
        AuthRoutes.handleLogin(loginRequest("Pass-1234", "203.0.113.5"), locked);
        assertTrue(location(locked).contains("登录失败次数过多"), location(locked));
        verify(locked, never()).setHeader(org.mockito.ArgumentMatchers.eq("Set-Cookie"), anyString());

        // 换一个来源 IP 不受影响（防止攻击者借此锁死受害者的所有登录）
        HttpResponse other = mock(HttpResponse.class);
        AuthRoutes.handleLogin(loginRequest("Pass-1234", "198.51.100.7"), other);
        verify(other, atLeastOnce()).setHeader(org.mockito.ArgumentMatchers.eq("Set-Cookie"), anyString());
    }

    @Test
    void limitedWrites429WithRetryAfterAndErrorCode() throws Throwable {
        AbuseGuard guard = new AbuseGuard(() -> 0L, java.time.LocalDateTime::now, java.util.HashMap::new);
        for (int i = 0; i < AbuseGuard.LOGIN_MAX_FAILURES_PER_ACCOUNT; i++) {
            guard.loginFailed("a@example.com", null);
        }
        HttpResponse response = mock(HttpResponse.class);

        RouteSupport.limited(response, guard.loginBlocked("a@example.com", null));

        verify(response).setHttpStatus(HttpStatus.valueOf(429));
        verify(response).setHeader("Retry-After", "900");
        ArgumentCaptor<String> body = ArgumentCaptor.forClass(String.class);
        verify(response).write(body.capture());
        assertTrue(body.getValue().contains("\"error_code\":\"RATE_LIMITED\""), body.getValue());
        assertTrue(body.getValue().contains("\"retry_after\":900"), body.getValue());
        assertTrue(body.getValue().contains("\"success\":false"), body.getValue());
    }
}
