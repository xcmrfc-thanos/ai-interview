import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { api } from "@/shared/api"

export type Role = string | null

const sessionKey = ["session"] as const

export const sessionApi = {
  /** 当前会话角色；未登录（401）或探测失败均视为未登录。 */
  role: async (): Promise<Role> => {
    try {
      return (await api.get<{ success: boolean; role: string | null }>("/api/check_role")).role ?? null
    } catch {
      return null
    }
  },
  login: (body: { email: string; password: string }) => api.post("/api/login", body),
  register: (body: Record<string, string>) => api.post("/api/register", { ...body, role: "applicant" }),
  logout: () => api.post("/api/logout"),
}

/** 会话角色是服务端状态：进 TanStack Query，不放 zustand。 */
export const useSessionRole = () =>
  useQuery({ queryKey: sessionKey, queryFn: sessionApi.role, staleTime: Number.POSITIVE_INFINITY, retry: false })

export const useLogin = () => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: sessionApi.login,
    // 导航前先把最新角色写进缓存：否则守卫读到登录前缓存的「未登录」会把用户弹回登录页
    onSuccess: () => queryClient.fetchQuery({ queryKey: sessionKey, queryFn: sessionApi.role, staleTime: 0 }),
  })
}

export const useRegister = () => useMutation({ mutationFn: sessionApi.register })

export const useLogout = () => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: sessionApi.logout,
    // 无论登出请求成败都清空全部缓存：同一浏览器换号登录不会看到上一个用户的数据
    onSettled: () => {
      queryClient.clear()
      queryClient.setQueryData(sessionKey, null)
    },
  })
}
