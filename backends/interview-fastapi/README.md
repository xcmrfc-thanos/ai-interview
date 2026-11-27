# interview-fastapi（FastAPI 并行服务）

与 `backends/interview-server`（Java Feat）平行的 Python FastAPI 实现。
根目录 Flask 仍作行为参考；本服务独立目录、独立端口，互不覆盖。

当前进度：P0–P3 完成；P4 Copilot REST 完成；P5 WS 仅 ready/end 骨架。
待办：mock/reviews/optimize、准备包 LLM、Copilot ASR/LLM 运行时、SPA 静态托管。
计划：`docs/superpowers/plans/2026-11-02-interview-fastapi-plan.md`。

## 运行要求

- Python 3.12+（`py -3.12 --version`）
- 本机代理 `127.0.0.1:10808`（首次装依赖时使用）

## 启动

```powershell
powershell -File backends/interview-fastapi/start.ps1
```

启动后：

- `http://127.0.0.1:18082/api/health` → `{"status":"ok"}`
- `http://127.0.0.1:18082/docs` → OpenAPI Swagger

## 环境变量

| 变量 | 默认值 | 说明 |
|---|---|---|
| `SERVER_PORT` | `18082` | 监听端口（避开 Java `18081`） |
| `SERVER_HOST` | `127.0.0.1` | 监听地址 |
| `AI_INTERVIEW_DATABASE_URL` | `instance/ai_interview_local.db` | 业务库路径（后续接入） |
| `WEB_DIST_DIR` | `frontend/dist` | SPA 产物（后续静态托管） |
| `CORS_ORIGINS` | 空 | 逗号分隔；未配置则不开跨域 |
| `LLM_API_KEY` 等 | 同 Java / Flask | 从仓库根 `.env` 自动加载 |

## 目录结构

```
app/
  main.py       # 入口（对标 InterviewServerApplication）
  config.py     # 环境配置
  web/          # HTTP 路由
  copilot/      # WS / 会话运行时（待实现）
  svc/          # 业务服务（待实现）
  db/           # 数据访问（待实现）
tests/
```

## 测试

```powershell
cd backends/interview-fastapi
.\.venv\Scripts\python.exe -m pytest -q
```
