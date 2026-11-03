# interview-fastapi 实现计划（前端不动）

> 日期：2026-11-02  
> 约束：**不改 `web/` 前端源码**；契约以 `docs/api-contract.md` 为准；根目录 Flask 与 Java `interview-server` 保持不动。  
> 目标：`services/interview-fastapi` 逐步成为可独立对接现有 SPA 的第三后端（默认端口 `18082`）。

## 总原则

- 路径/字段/状态码对齐契约；Cookie 会话行为对齐 Java（内存 `ai_session`，见契约 D7）。
- 复用仓库根 `instance/ai_interview_local.db`；密码兼容 werkzeug `scrypt:` / 明文升级。
- 每阶段可测：写测试 → 实现 → `pytest` 绿。
- 不做 Socket.IO legacy；只做裸 WS `/ws/copilot`。
- SPA：仅后端静态托管已有 `web/dist`，不改前端工程。

## 目录落地

```
services/interview-fastapi/
  app/
    main.py
    config.py
    web/          # auth / users / resumes / plans / … / ready / spa
    copilot/      # WS runtime
    svc/          # LLM / ASR / 业务
    db/           # engine、session、models、password
    auth/         # SessionStore + Depends
  tests/
```

## 阶段清单

### P0 — 骨架（已完成）
- [x] 目录、`/api/health`、`start.ps1`、基础测试

### P1 — DB + 鉴权（优先开工）
- [x] SQLAlchemy 引擎绑定 `AI_INTERVIEW_DATABASE_URL`
- [x] `users` / `applicants` 最小模型
- [x] werkzeug 兼容密码校验/哈希
- [x] 内存 `SessionStore` + Cookie `ai_session`
- [x] `POST /api/register` `POST /api/login` `POST /api/logout` `GET /api/check_role`
- [x] `Depends(require_applicant)` 供后续路由复用
- [x] 契约测试：注册→登录→check_role→logout

### P2 — 观测
- [x] `GET /api/ready`（db 探测；asr 暂可 `false`/跳过）
- [x] `GET /api/metrics` 最小 counters

### P3 — 核心 REST（登录后主路径）
- [x] §2 users + voice-profile
- [x] §3 resumes（上传/列表/status；分析可先异步桩）
- [x] §4 interview-plans 列表/创建/详情/PATCH/软删（准备包 LLM 生成待接）
- [x] §7 knowledge CRUD/import/rebuild-index
- [x] §7 settings/llm

### P4 — 会话类 REST
- [x] §5 copilot sessions pause/resume/end
- [ ] §7 mock-interviews
- [ ] §7 reviews + export
- [ ] §7 resume-optimizations

### P5 — Copilot WS
- [x] `/ws/copilot` Cookie 鉴权 + `ready`
- [~] 控制帧：end 已通；start/pause/resume 骨架 ACK（完整运行时待接）
- [ ] v2 音频帧解析与 ASR 接入（复用/移植 mica 或 sherpa 客户端）
- [ ] LLM 流式 answer 事件（对齐契约 §6）

### P6 — SPA 静态（可选，不改前端）
- [ ] 挂载 `WEB_DIST_DIR` + SPA fallback + 兼容 302 别名
- [ ] 文档说明：前端仍可用 Vite proxy 指到 `18082`

### P7 — 收尾
- [ ] 更新 `README_PLAN.md`、服务 README、契约 §8 登记 FastAPI 实现差异（若有）
- [ ] 冒烟：health/ready + 登录全链路

## 非目标（本期不做）

- 修改 `web/` 任何文件
- 迁移/删除根目录 Flask
- 改 Java `interview-server`
- 企业端遗留 API

## 验收

- `cd services/interview-fastapi && .\.venv\Scripts\python.exe -m pytest -q` 全绿
- 手动：`start.ps1` 后 `/api/health`、登录契约路径可用
- 前端零改动；需要联调时仅改 Vite 环境变量/代理端口（属本地配置，不入库前端源码改动则跳过）
