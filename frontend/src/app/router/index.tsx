import { Suspense, useEffect } from "react"
import { matchPath, Navigate, type RouteObject, useRoutes } from "react-router"
import { RequireApplicant } from "@/app/guards/require-applicant"
import { AppShell } from "@/app/layout/app-shell"
import { ROUTES, type RouteDefinition } from "./route-manifest"

const APP_NAME = "面试 Copilot"

/** 按路径在清单中查找路由定义（标题、导航归属等元信息）。 */
export function findRoute(pathname: string): RouteDefinition | undefined {
  return ROUTES.find((route) => matchPath(route.path, pathname))
}

function DocumentTitle({ title }: { title: string }) {
  useEffect(() => {
    document.title = title === APP_NAME ? APP_NAME : `${title} · ${APP_NAME}`
  }, [title])
  return null
}

function toRoute({ path, title, component: Page }: RouteDefinition): RouteObject {
  return {
    path,
    element: (
      <>
        <DocumentTitle title={title} />
        <Suspense fallback={null}>
          <Page />
        </Suspense>
      </>
    ),
  }
}

// 声明式路由（非 data router）：不使用 loader/action，避免引入整套 data router 运行时
const routeObjects: RouteObject[] = [
  ...ROUTES.filter((route) => route.access === "public").map(toRoute),
  {
    element: (
      <RequireApplicant>
        <AppShell />
      </RequireApplicant>
    ),
    children: ROUTES.filter((route) => route.access === "applicant").map(toRoute),
  },
  { path: "*", element: <Navigate to="/" replace /> },
]

export function AppRoutes() {
  return useRoutes(routeObjects)
}
