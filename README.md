<div align="center">

<img src="docs/assets/banner-main.svg" width="100%" alt="面试 Copilot · ai-interview"/>

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org)
[![Flask](https://img.shields.io/badge/Flask-3.1-000000?style=for-the-badge&logo=flask&logoColor=white)](https://flask.palletsprojects.com)
[![Java](https://img.shields.io/badge/Java-8-FFA500?style=for-the-badge&logo=openjdk&logoColor=white)](https://openjdk.org)
[![React](https://img.shields.io/badge/React_19-Vite·TanStack_Query·Tailwind_v4-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev)
[![SQLite](https://img.shields.io/badge/SQLite-单机库-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://sqlite.org)
[![License](https://img.shields.io/badge/License-木兰宽松许可证_v2-blue?style=for-the-badge)](LICENSE)

[![py 测试](https://img.shields.io/badge/py_测试-161_全绿-10B981?style=flat-square)](#-测试与验收)
[![java 测试](https://img.shields.io/badge/java_测试-127_全绿-10B981?style=flat-square)](#-测试与验收)
[![fastapi 测试](https://img.shields.io/badge/fastapi_测试-18_全绿-10B981?style=flat-square)](#-测试与验收)
[![依赖安全](https://img.shields.io/badge/已知依赖通告-0-10B981?style=flat-square)](#-测试与验收)
[![双后端互认](https://img.shields.io/badge/双后端账号与加密配置互认-已实测-4F46E5?style=flat-square)](#-模型配置设置页加密存储)

`双后端同契约：Python Flask ｜ Java interview-server，二选一部署` · `SPA 前端一次构建，两个后端同源托管`

**架构总览**：[ARCHITECTURE.md](ARCHITECTURE.md) ｜ **接口契约**：[docs/api-contract.md](docs/api-contract.md) ｜ **开发历程**：[README_PLAN.md](README_PLAN.md)

</div>

---

## 📖 目录导航

[✨ 项目亮点](#-项目亮点) ｜ [📸 界面预览](#-界面预览) ｜ [🏗️ 总体架构](#️-总体架构) ｜ [⚡ 实时主链路](#-实时主链路) ｜ [🧩 服务矩阵](#-服务矩阵) ｜ [📁 仓库结构](#-仓库结构) ｜ [🚀 快速开始](#-快速开始) ｜ [🔌 端口规划](#-端口规划) ｜ [🤖 模型配置](#-模型配置设置页加密存储) ｜ [⚙️ 环境变量](#️-环境变量) ｜ [🧪 测试与验收](#-测试与验收) ｜ [📚 文档地图](#-文档地图) ｜ [⚠️ 业务边界](#️-业务边界与免责声明) ｜ [🛠️ 开发约定](#️-开发约定) ｜ [📄 许可证](#-许可证)

## ✨ 项目亮点

- 🎯 **同一份岗位上下文贯穿全程** —— 面试计划（公司/岗位/JD/简历/技术标签）→ 生成 30/60/90 秒自我介绍与准备包 → 实战 → 复盘 → 简历优化，闭环而非孤立对话；
- 🎙️ **实时 Copilot** —— 浏览器 AudioWorklet 采集 PCM16/16kHz，裸 WebSocket 二进制帧（v2 带序号 ACK + 背压丢弃），增量转写、说话人分流（采集来源优先、仅麦克风时声纹验证，外放回声自动去重），面试官问完自动给出回答要点与参考回答；
- 🤖 **双后端同契约** —— Python Flask 与 Java interview-server 实现同一份 REST+WS 契约、共享同一个 SQLite 库，任一端注册的账号可在另一端登录，前端无感切换；`docs/api-contract.md` 为唯一事实源；
- 🔐 **模型配置可视化 + 加密存储** —— 设置页配置提供商/模型/API Key，Fernet 加密落库（密钥来自 `.env`，明文不回显），**py 与 java 双向解密互认已实测**；运行时读库优先、`.env` 兜底；
- 🗣️ **ASR 双后端** —— `ASR_BACKEND=builtin`（进程内 sherpa-onnx 流式，自解析零依赖）/ `gateway`（mica-voice-gateway，18080 解码服务）/ `auto` 自动降级；网关为实时面试特化（静音判停 + 短问句延迟判停），QC/长文案建议走 offline ASR；
- 📝 **流式逐字平滑** —— LLM 流式分片整块到达、前端 `use-smooth-text` 逐字上屏（追赶式速度自适应），转写气泡与参考回答带打字光标与流式角标；
- 📊 **统一复盘** —— 汇总实时辅助与模拟面试的问题、多维评分（ScoreRing/Progress）、事实风险与下一步任务，一键转简历优化；
- 🧭 **前端工程化** —— 按 `app → features → shared` 分层（Biome 强制依赖方向）、服务端状态统一走 TanStack Query、路由清单驱动导航与懒加载；设计令牌为 oklch 中性灰 + 靛蓝，浅色 / 深色 / 跟随系统三档，关键文字对比度 ≥ 4.5:1；
- 🧪 **工程质量** —— py 161 + java 127 + fastapi 18 + 网关 9 测试全绿、依赖通告归零（pip-audit 复扫）、双后端账号与模型配置互认实测、无头浏览器逐页回归、reduced-motion 全局降级。

## 📸 界面预览

> 截图使用 `scripts/seed_demo.py` 生成的虚构演示数据（公司、简历与问答均为示例）。

<table>
  <tr>
    <td width="50%"><img src="docs/assets/screenshots/landing.png" alt="首页：实时辅助演示面板"/><br/><sub><b>首页</b> · 实时辅助演示</sub></td>
    <td width="50%"><img src="docs/assets/screenshots/workspace-dark.png" alt="工作台（深色）"/><br/><sub><b>工作台</b> · 下一站与数据概览（深色）</sub></td>
  </tr>
  <tr>
    <td><img src="docs/assets/screenshots/plan-detail.png" alt="面试计划详情与准备包"/><br/><sub><b>面试计划</b> · 准备进度、关联简历与准备包</sub></td>
    <td><img src="docs/assets/screenshots/review-detail.png" alt="复盘详情"/><br/><sub><b>复盘</b> · 多维评分、事实风险与下一步行动</sub></td>
  </tr>
  <tr>
    <td><img src="docs/assets/screenshots/knowledge-dark.png" alt="知识库（深色）"/><br/><sub><b>知识库</b> · 结构化条目作为回答证据（深色）</sub></td>
    <td align="center"><img src="docs/assets/screenshots/mobile-plan.png" width="45%" alt="移动端计划详情"/><br/><sub><b>移动端</b> · 390px 自适应</sub></td>
  </tr>
</table>

想在本地看到同样的界面：

```bash
# 生成独立演示库（拒绝覆盖真实运行库 ai_interview_local.db）
py -3 scripts/seed_demo.py --database instance/demo.db
# 用演示库启动，登录 demo@example.com / Demo12345!
AI_INTERVIEW_DATABASE_URL=sqlite:///demo.db py -3 backends/flask/app.py
```

## 🏗️ 总体架构

<div align="center">

<img src="docs/assets/architecture.svg" width="100%" alt="总体架构：浏览器 → 18081 双后端 → ASR/LLM/SQLite"/>

</div>

浏览器 AudioWorklet 采集 PCM16 → 裸 WS `/ws/copilot` → 18081 双后端（py / java 二选一，同一份契约）→ 进程内或网关 ASR + 流式 LLM → SQLite 单机存储。完整分层与数据流见 [ARCHITECTURE.md](ARCHITECTURE.md)。

```text
客户端 ──REST /api──▶ 18081 入口（py｜java）──▶ ASR（builtin 进程内 ｜ gateway :18080）
       ──WS /ws/copilot（v2 帧）─┘            └──HTTPS 流式──▶ LLM（siliconflow/ark/OpenAI 兼容）
18081 ◀──▶ SQLite instance/（py·java 共享，模型配置 Fernet 加密行）
```

## ⚡ 实时主链路

<div align="center">

<img src="docs/assets/pipeline.svg" width="100%" alt="实时 Copilot 主链路：采集 → 传输 → 转写 → 话轮 → 生成 → 上屏"/>

</div>

六段全链路：**采集**（双轨：系统声音 = 面试官、麦克风 = 本人；仅麦克风时按声纹分流）→ **传输**（v2 帧每来源独立 seq/ACK + 背压丢弃）→ **转写**（partial/final，1.2s 判停）→ **话轮装配**（外放回声去重、问句特征或 0.8s 静音判定问完、当前题落库）→ **检索**（个人知识库 BM25 取前 3 条 + 简历摘要）→ **LLM 流式**（NDJSON 三段产出、取消令牌）→ **逐字平滑上屏**（转写气泡按说话人分级、aria-live 读屏支持）。事件与载荷契约见 [docs/api-contract.md §6](docs/api-contract.md)。

## 🧩 服务矩阵

| 组件 | 技术栈 | 职责 | 端口 |
|---|---|---|---|
| frontend/ 前端 | React 19 · Vite · TS · TanStack Query · Tailwind v4 | SPA 页面 + AudioWorklet 采集，产物 `frontend/dist` | —（由后端托管）|
| Python 后端 | Flask 3.1 · flask-sock · SQLAlchemy · sherpa-onnx | 页面/REST/WS 全量契约 + 进程内 ASR | 18081 |
| Java 后端 | interview-server（feat 框架）| 同一份契约的第二实现，共享同一 SQLite | 18081 |
| FastAPI 后端 | FastAPI · SQLAlchemy 2 · uvicorn | 并行实现骨架（核心 REST + WS 握手） | 18082 |
| mica-voice-gateway | Java · sherpa-onnx | ASR 解码特化服务（实时面试判停策略） | 18080 |

## 📁 仓库结构

| 目录 | 内容 |
|---|---|
| `frontend/` | React 前端工程（唯一前端；构建产物 `frontend/dist/` 不入库，由后端托管） |
| `backends/flask/` | Python 后端（入口 `app.py`，18081）：`routes/` `services/` `models/` `utils/` `tests/` |
| `backends/interview-server/` | Java 主程（`start.ps1` 一键构建启动，`mvn test` 全量测试，18081） |
| `backends/interview-fastapi/` | FastAPI 并行后端骨架（`start.ps1`，18082） |
| `backends/mica-voice-gateway/` | 旧 ASR 网关（`start-gateway.ps1`，18080） |
| `docs/` | 接口契约（唯一事实源）、页面清单、设计规格与计划 |
| `scripts/` | 跨后端验收脚本（`verify_copilot_ws_flow.py` 真实 ASR+LLM 全链路） |
| `data/knowledge/` | 知识库种子数据 |
| `instance/` `uploads/` `third_party/` `.env` | 各后端共享的运行库、上传目录、ASR 模型、配置（均不入库，留在仓库根） |

> 各后端里的相对路径（`UPLOAD_DIR`、`MICA_VOICE_MODELS_DIR`、sqlite 库等）一律相对**仓库根**解析，与启动目录无关。

## 🚀 快速开始

**前置要求**

| 依赖 | 版本 | 自检 |
|---|---|---|
| Python | 3.12（`py -3`） | `py -3 -c "import flask"` |
| Node.js + pnpm | Node ≥ 18（仅前端构建需要） | `pnpm -v` |
| Java + Maven | JDK 8（仅 java 后端需要；macOS 用 `export JAVA_HOME=$(/usr/libexec/java_home -v 1.8)`） | `mvn -v` |
| sherpa-onnx | 可选（builtin ASR） | 见 `third_party/mica-voice/models` |

**最小链路（py 后端，5 步）**

```bash
# 1. 安装依赖
py -3 -m pip install -r backends/flask/requirements.txt
# 2. 配置：复制模板并填入 LLM_API_KEY（必填），其余按需
cp .env.example .env
# 3. 构建前端（已有 frontend/dist 可跳过）
cd frontend && pnpm install && pnpm build && cd ..
# 4. 启动（18081，任意目录启动均可）
py -3 backends/flask/app.py
# 5. 浏览器访问 http://127.0.0.1:18081 注册/登录
```

**验证（跑通标志）**

```bash
curl http://127.0.0.1:18081/api/health        # {"status":"ok"} = 服务正常
py -3 -m pytest backends/flask -q             # 161 passed（测试使用临时库，不碰运行库）
```

**可选：Java 后端**

<details>
<summary>展开（与 py 互斥，同为 18081）</summary>

```powershell
backends\interview-server\start.ps1     # mvn package + 启动，自动读项目根 .env
cd backends/interview-server ; mvn test # 127 tests
```
共享同一 `instance/ai_interview_local.db` 与 `.env`：任一端注册的账号可在另一端登录（密码哈希与 werkzeug 逐字节兼容），模型配置在设置页保存后两个后端互相可读（加密互操作已实测）。

> Java 端不负责建表：全新的空库请先启动一次 Flask（启动时 `db.create_all()`）。
</details>

## 🔌 端口规划

| 端口 | 服务 | 说明 |
|---|---|---|
| **18081** | py 或 interview-server（二选一） | 唯一对外入口：`/api` `/ws` `/uploads` + SPA 托管 |
| 18080 | mica-voice-gateway | ASR 解码，后端内部依赖，前端永不直连 |
| 5173 | vite dev | 前端开发模式，代理 → 18081 |

部署形态：`pnpm build` → `frontend/dist` 同源相对路径 → nginx 反代 `/api` `/ws` `/uploads` 到 18081（现成配置见 [frontend/README.md](frontend/README.md)）。跨域直连方案（`VITE_API_BASE` + `CORS_ORIGINS`）已支持但浏览器会丢会话 Cookie——**Cookie 会话请走反代**。

## 🤖 模型配置（设置页加密存储）

<div align="center">

<img src="docs/assets/settings-enc.svg" width="100%" alt="模型配置：Fernet 加密落库与双后端互认"/>

</div>

- 登录后 **设置 → 模型配置**：提供商（siliconflow / ark / OpenAI 兼容）、Base URL、主模型 / Copilot 快模型 / 思考模型、API Key；
- API Key 经 **Fernet 加密落库**（密钥来自 `.env` 的 `CONFIG_ENCRYPTION_KEY`，缺省由 `APP_SECRET_KEY` 派生），页面只显示末 4 位掩码，留空保存 = 保留原密钥；
- 配置全站共用，**只有管理员能改**（`ADMIN_EMAILS`，未配置时为最早注册的账号），其他账号只读；
- Base URL 只接受公网 https，解析到内网 / 回环 / 云元数据地址一律拒绝（本地模型需 `LLM_ALLOW_PRIVATE_BASE_URL=1`）；
- 全站共用一把 Key，因此**按用户限额**：每人每分钟 20 次、每天 300 次 AI 操作（`LLM_USER_PER_MINUTE` / `LLM_USER_DAILY_LIMIT`，管理员不受限），超限返回 429；登录失败 5 次锁定 15 分钟、同一 IP 每小时最多注册 5 个账号；
- 运行时**读库优先、`.env` 兜底**，保存即生效（5s TTL 缓存失效）；
- py 与 java 共享同一 SQLite + 同一派生密钥，**双向解密互认已实测**；
- 接口：`GET/PUT /api/settings/llm`（契约见 [docs/api-contract.md](docs/api-contract.md)）。

## ⚙️ 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `LLM_API_KEY` | —（必填） | LLM 密钥；也可在设置页加密保存（优先） |
| `LLM_PROVIDER` | `siliconflow` | `ark`（火山方舟）/ OpenAI 兼容 |
| `LLM_BASE_URL` `LLM_MODEL` `LLM_COPILOT_MODEL` `LLM_THINK_MODEL` | 见 `.env.example` | 模型三件套，设置页可覆盖 |
| `APP_SECRET_KEY` | 随机（重启失效） | 会话签名 + 配置加密派生源，**生产必配**；示例占位值或少于 16 字符时拒绝启动 |
| `CONFIG_ENCRYPTION_KEY` | 回退 `APP_SECRET_KEY` | 模型配置加密专用密钥 |
| `ADMIN_EMAILS` | 最早注册的账号 | 可修改全站模型配置的账号，逗号分隔 |
| `LLM_ALLOW_PRIVATE_BASE_URL` | 关 | `1` = 允许 Base URL 指向本机 / 内网（本地模型） |
| `COOKIE_SECURE` | 关 | `1` = 会话 Cookie 只走 https（https 部署时打开） |
| `ASR_GATEWAY_TOKEN` | 未配置时仅本机可连 | ASR 网关握手令牌；后端连网关自动携带 |
| `LLM_USER_PER_MINUTE` `LLM_USER_DAILY_LIMIT` | 20 / 300 | 每个用户的 AI 调用上限（一次实时回答 / 准备包 / 评分各算一次），`0` = 不限，管理员不受限 |
| `TRUST_PROXY_HEADERS` | 关 | 反代部署设 `1` 并让 nginx 写 `X-Real-IP`，登录 / 注册限流才按真实 IP 计数（见 [frontend/README.md](frontend/README.md)） |
| `ASR_BACKEND` | `auto` | `builtin`（进程内）/ `gateway`（18080）/ `auto` |
| `SPA_ENABLED` | 开 | 默认托管 `frontend/dist`；`0` = 只提供 API/WS（前后端分离部署） |
| `SERVER_PORT` `SERVER_HOST` | 18081 / 127.0.0.1 | py 入口；java 用同名变量 |
| `CORS_ORIGINS` | 关 | 跨域白名单（走反代时不需要） |
| `SHERPA_ENDPOINT_SILENCE` | 1.2 | builtin ASR 静音判停秒数 |

## 🧪 测试与验收

```bash
py -3 -m pytest backends/flask -q            # Python：161 passed
cd backends/interview-fastapi && py -3 -m pytest -q   # FastAPI：18 passed
cd backends/interview-server && mvn test     # Java：127 tests，BUILD SUCCESS
cd backends/mica-voice-gateway && mvn test   # 网关：9 tests
cd frontend && pnpm check && pnpm build      # 前端：tsc 类型检查 + Biome（含分层规则）+ 构建
py -3 -m pip_audit -r backends/flask/requirements.txt --no-deps   # 依赖通告：0
```

E2E 已实测：SPA 托管、登录会话、业务 API、WS 鉴权/归属校验、模型配置加密链路与双后端账号互认；前端在两个后端上用无头浏览器逐页回归（浅色 / 深色 / 390px）。

## 📚 文档地图

| 文档 | 内容 |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | 完整架构、ASR 双入口、端口与部署形态 |
| [docs/api-contract.md](docs/api-contract.md) | REST + WS 契约（双后端唯一事实源） |
| [README_PLAN.md](README_PLAN.md) | 迭代计划与验收记录 |
| [docs/web-ui-optimization-plan.md](docs/web-ui-optimization-plan.md) | UI 商业化改造计划与验收 |
| [frontend/README.md](frontend/README.md) | 前端分层架构、数据与样式约定、nginx 反代配置 |
| [.impeccable.md](.impeccable.md) | 设计上下文：品牌、设计令牌与设计原则 |

## ⚠️ 业务边界与免责声明

- 所有生成内容**基于用户上传的简历事实与岗位 JD**，不虚构项目与经历；无依据时明确使用"理论理解"口径；
- 本项目为**个人单机部署形态**设计（单进程 + SQLite），未做多人并发与公网加固；
- 企业端（ATS 旧模型）已归档，仅保留数据兼容，不在产品导航中；
- 输出仅供参考，不构成求职/面试建议。

## 🛠️ 开发约定

- **契约优先**：改接口先改 `docs/api-contract.md`，py 与 java 两侧同步实现；
- 测试随代码走：路由/服务层改动需带 pytest 用例，java 侧同；前端改动需通过 `pnpm check`；
- 前端只经功能切片的 `api/` 层访问后端，两个后端的字段差异在 api 层归一（见契约 §8 D11）；
- 提交信息遵循 `type(scope): 中文描述` 惯例（feat/fix/perf/chore/docs）。

## 📄 许可证

[木兰宽松许可证 · 第 2 版](LICENSE)（Mulan PSL v2）。
