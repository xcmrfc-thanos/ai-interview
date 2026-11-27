package com.aiinterview.server.web;

import com.aiinterview.server.svc.LlmSettingsService;
import com.alibaba.fastjson2.JSONObject;
import tech.smartboot.feat.core.server.HttpRequest;
import tech.smartboot.feat.core.server.HttpResponse;
import tech.smartboot.feat.router.Router;

/** 模型设置路由：GET/PUT /api/settings/llm（登录保护，契约与 Python route_settings.py 对齐）。 */
public final class SettingsRoutes {

    private SettingsRoutes() {
    }

    public static void register(Router router) {
        RouteSupport.route(router, "/api/settings/llm", "GET", (ctx) -> handleGet(ctx.Request, ctx.Response));
        RouteSupport.route(router, "/api/settings/llm", "PUT", (ctx) -> handlePut(ctx.Request, ctx.Response));
    }

    /** 全站共用一行配置且持有服务端 API Key：只有管理员能改（规则见 SecurityPolicy）。 */
    static boolean isAdmin(SessionStore.Session session) {
        java.util.Map<String, Object> user = com.aiinterview.server.db.UserDao.findById(session.userId);
        String email = user == null ? null : String.valueOf(user.get("email"));
        return com.aiinterview.server.SecurityPolicy.isAdmin(
            email, session.userId, com.aiinterview.server.db.UserDao.firstUserId(), System.getenv());
    }

    static void handleGet(HttpRequest request, HttpResponse response) throws Throwable {
        SessionStore.Session session = RouteSupport.require(request, response);
        if (session == null) {
            return;
        }
        JSONObject config = LlmSettingsService.getConfig();
        config.put("can_edit", isAdmin(session));
        JSONObject body = new JSONObject();
        body.put("success", true);
        body.put("config", config);
        RouteSupport.ok(response, body.toJSONString());
    }

    static void handlePut(HttpRequest request, HttpResponse response) throws Throwable {
        SessionStore.Session session = RouteSupport.require(request, response);
        if (session == null) {
            return;
        }
        if (!isAdmin(session)) {
            RouteSupport.error(response, 403, "只有管理员可以修改模型配置");
            return;
        }
        JSONObject payload = RouteSupport.parseBody(request);
        try {
            LlmSettingsService.update(payload);
        } catch (IllegalArgumentException e) {
            RouteSupport.error(response, 400, e.getMessage());
            return;
        }
        RouteSupport.ok(response, "{\"success\":true}");
    }
}
