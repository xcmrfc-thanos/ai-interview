import { type ReactNode, useEffect } from "react"
import { Navigate } from "react-router"
import { useAuth } from "@/features/session"

/** 求职者路由守卫：首次进入时校验会话角色，未登录或非求职者跳转登录页。 */
export function RequireApplicant({ children }: { children: ReactNode }) {
  const { role, checked, checkRole } = useAuth()
  useEffect(() => {
    if (!checked) void checkRole()
  }, [checked, checkRole])
  if (!checked) return null
  if (role !== "applicant") return <Navigate to="/login" replace />
  return children
}
