import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import type { ReactNode } from "react"

// 服务端状态统一走 TanStack Query（对齐 OpenModel）：
// 查询最多重试 1 次且只对 5xx / 网络错误重试，4xx（含 401）不重试；不在窗口聚焦时重拉；变更不自动重试。
const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: (failureCount, error) => {
        if (failureCount >= 1) return false
        const status = (error as { status?: number }).status
        return !(status && status < 500)
      },
      refetchOnWindowFocus: false,
    },
    mutations: { retry: false },
  },
})

export function AppProviders({ children }: { children: ReactNode }) {
  return <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
}
