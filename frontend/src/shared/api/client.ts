// 统一 API client：契约见 docs/api-contract.md
// 错误统一抛 ApiError(message, status)，业务代码 catch 后可直接展示 message

// 前后端分离打包：构建时设 VITE_API_BASE=http://127.0.0.1:5000（后端地址），
// dist 即可由任意静态服务器托管；未设置 = 同源部署（dist 由后端托管或反向代理），行为不变。
// 跨源时需后端配置 CORS_ORIGINS 允许前端来源，且 Cookie 走 include。
export const API_BASE = ((import.meta.env.VITE_API_BASE as string | undefined) ?? "").replace(/\/+$/, "");

export class ApiError extends Error {
  status: number;
  /** 原始响应体（如模拟面试评分失败 503 时的 evaluation.retryable） */
  body: unknown;
  constructor(status: number, message: string, body: unknown = null) {
    super(message);
    this.status = status;
    this.body = body;
  }
}

export class UnauthorizedError extends ApiError {
  constructor(message = "用户未登录") {
    super(401, message);
  }
}

type Options = {
  method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  body?: unknown;
  formData?: FormData;
  signal?: AbortSignal;
};

async function request<T>(path: string, opts: Options = {}): Promise<T> {
  const crossOrigin = API_BASE !== "" && API_BASE !== globalThis.location.origin;
  const init: RequestInit = {
    method: opts.method ?? "GET",
    credentials: crossOrigin ? "include" : "same-origin",
    signal: opts.signal,
  };
  if (opts.formData) {
    init.body = opts.formData;
  } else if (opts.body !== undefined) {
    init.headers = { "Content-Type": "application/json" };
    init.body = JSON.stringify(opts.body);
  }
  const res = await fetch(API_BASE + path, init);
  const text = await res.text();
  let data: unknown = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = null;
    }
  }
  if (res.status === 401) {
    // 带上后端文案：登录接口的 401 是「邮箱或密码错误」，原先一律显示成「用户未登录」
    throw new UnauthorizedError(messageOf(data) || undefined);
  }
  // 部分旧接口校验失败时仍回 200 + success:false：同样按失败处理，避免页面把失败当成功
  const failed = data && typeof data === "object" && (data as { success?: unknown }).success === false;
  if (!res.ok || failed) {
    throw new ApiError(res.ok ? 400 : res.status, messageOf(data) || `请求失败（${res.status}）`, data);
  }
  return data as T;
}

function messageOf(data: unknown): string {
  if (data && typeof data === "object" && "message" in data) {
    const m = (data as { message: unknown }).message;
    if (typeof m === "string") return m;
  }
  return "";
}

export const api = {
  get: <T>(path: string, signal?: AbortSignal) => request<T>(path, { signal }),
  post: <T>(path: string, body?: unknown) => request<T>(path, { method: "POST", body }),
  patch: <T>(path: string, body?: unknown) => request<T>(path, { method: "PATCH", body }),
  put: <T>(path: string, body?: unknown) => request<T>(path, { method: "PUT", body }),
  delete: <T>(path: string) => request<T>(path, { method: "DELETE" }),
  upload: <T>(path: string, formData: FormData) => request<T>(path, { method: "POST", formData }),
};
