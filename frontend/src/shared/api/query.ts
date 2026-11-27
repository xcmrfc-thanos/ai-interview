import { type QueryKey, useMutation, useQueryClient } from "@tanstack/react-query"
import { ApiError } from "./client"

/** 查询重试策略：最多重试 1 次，且只对 5xx / 网络错误重试。 */
export function queryRetry(failureCount: number, error: unknown): boolean {
  if (failureCount >= 1) return false
  if (error instanceof ApiError && error.status < 500) return false
  return true
}

/** 统一错误文案：ApiError 用后端 message，其余用调用方兜底句（不把原始异常文本直接给用户）。 */
export function errorMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiError && error.message) return error.message
  return fallback
}

type InvalidateTarget<TData, TVariables> = QueryKey | QueryKey[] | ((data: TData, variables: TVariables) => QueryKey[])

/**
 * 成功后按前缀失效相关查询的变更 hook：创建 / 删除 / 状态迁移类写操作用它，
 * 列表与详情自动重拉，页面不再手动调用 load()。
 */
export function useInvalidatingMutation<TData, TVariables = void>(
  mutationFn: (variables: TVariables) => Promise<TData>,
  invalidate: InvalidateTarget<TData, TVariables>,
) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn,
    onSuccess: async (data, variables) => {
      const keys =
        typeof invalidate === "function"
          ? invalidate(data, variables)
          : Array.isArray(invalidate[0])
            ? (invalidate as QueryKey[])
            : [invalidate as QueryKey]
      await Promise.all(keys.map((queryKey) => queryClient.invalidateQueries({ queryKey })))
    },
  })
}

/**
 * 退避轮询间隔（配合 useQuery 的 refetchInterval）：active 期间从 initialMs 起每次 ×factor，封顶 maxMs；
 * updates 为该查询已成功更新的次数。标签页隐藏时 TanStack Query 默认暂停轮询。
 */
export function backoffInterval(
  active: boolean,
  updates: number,
  { initialMs = 2000, maxMs = 10000, factor = 1.5 } = {},
): number | false {
  if (!active) return false
  return Math.min(maxMs, initialMs * factor ** Math.max(0, updates - 1))
}
