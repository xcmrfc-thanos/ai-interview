import type { ReactNode } from "react"
import { Navigate } from "react-router"
import { useSessionRole } from "@/features/session"

/** 求职者路由守卫：会话角色未知时不渲染，非求职者跳转登录页。 */
export function RequireApplicant({ children }: { children: ReactNode }) {
  const { data: role, isPending } = useSessionRole()
  if (isPending) return null
  if (role !== "applicant") return <Navigate to="/login" replace />
  return children
}
