# frontend 前端工程

React 19 + Vite + Tailwind v4。前端是独立工程：开发在 5173，打包产物 `dist/` 交给 nginx（或后端托管）。

## 目录架构（app → features → shared，参照 OpenModel frontend-console）

```text
src/
├── main.tsx
├── app/                 只放壳层：入口、路由、守卫、布局、全局样式；不写业务请求与业务状态
│   ├── app.tsx
│   ├── router/          route-manifest.tsx = 路由 / 侧栏导航 / 页面标题的唯一事实来源
│   ├── guards/          RequireApplicant
│   ├── layout/          应用壳（侧栏）
│   └── styles/          index.css（设计 token 唯一来源）
├── features/<领域>/     业务切片：api/ 请求与查询 hook · model/ 状态 · ui/ 组件与 *-page.tsx · lib/ 领域工具
│   └── index.ts         唯一对外入口
└── shared/              与业务无关：ui/ 组件库 · api/ 请求客户端 · lib/ · hooks/
```

依赖方向只能是 `app → features → shared`：

- `shared` 不得依赖 `features` / `app`；`features` 不得依赖 `app`；
- 跨功能只能经对方 `index.ts` 导入，同一功能内部用相对路径；
- 没有顶层 `pages/`：页面是功能的 `ui/*-page.tsx`，由路由清单按命名导出懒加载；
- 路径别名只有 `@/app/*`、`@/features/*`、`@/shared/*`。

以上规则由 Biome `noRestrictedImports` 强制（`biome.json`），违规即 lint 报错。

## 数据与样式约定

- **服务端状态只走 TanStack Query**：每个功能在 `api/<名>.ts` 定义请求函数、查询 key 与 `useXxx` hook；
  写操作用 `useInvalidatingMutation` 按前缀失效；轮询用 `refetchInterval` + `backoffInterval`。不要在页面里手写 `useEffect` 拉取。
- **设计 token 唯一来源** `src/app/styles/index.css`（规则见仓库根 `.impeccable.md`）：只用语义 token，
  文字 / 链接用 `-text` 阶，不写 `dark:` 颜色类、渐变、发光与任意像素字号。

## 常用命令

```bash
pnpm dev          # 5173，代理 /api /ws /uploads 到 18081
pnpm check        # tsc 类型检查 + biome lint（含分层规则）
pnpm build        # 产物 dist/，由后端托管
```

## 端口架构（统一约定）

| 端口 | 服务 | 说明 |
|---|---|---|
| **18081** | 对外后端 API（py Flask，`SERVER_PORT` 可调） | 前端所有 `/api`、`/ws` 的唯一目标 |
| 18080 | mica-voice-gateway（ASR 解码） | 后端内部依赖，前端永不直连 |
| 5173 | vite dev 前端开发服务 | 仅开发用 |

- **开发**：`npm run dev` → 访问 http://localhost:5173，`/api`、`/ws` 由 vite 代理转发到 18081（`vite.config.ts`，可用 `VITE_BACKEND_URL` 覆盖）。
- **打包**：`npm run build` → `dist/`，产物为同源相对路径，不携带后端地址。

## 生产部署（nginx 反代，保持同源）

```nginx
server {
    listen 80;
    root /opt/ai-interview/frontend/dist;
    index index.html;

    location /api/ {
        proxy_pass http://127.0.0.1:18081;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;   # 配合后端 TRUST_PROXY_HEADERS=1：登录 / 注册限流按真实 IP 计数
    }
    location /ws/ {                       # 实时辅助 WebSocket
        proxy_pass http://127.0.0.1:18081;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_read_timeout 300s;
    }
    location /uploads/ { proxy_pass http://127.0.0.1:18081; }
    location / { try_files $uri /index.html; }
}
```

`X-Real-IP` 由 nginx 用 `$remote_addr` 覆盖写入，客户端无法伪造；后端只在设置了 `TRUST_PROXY_HEADERS=1` 且请求来自本机 / 内网（即确实经过反代）时才采用它。

注意：会话基于 Cookie，浏览器同源策略要求前端与 `/api` 同源（即必须走反代），不要让页面跨源直连后端端口。
（`VITE_API_BASE` + 后端 `CORS_ORIGINS` 仅用于 token 认证场景的实验。）
