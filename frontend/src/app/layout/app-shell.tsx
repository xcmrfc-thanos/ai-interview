import { LogOut, MessagesSquare, Plus, UserRound } from "lucide-react"
import { Suspense } from "react"
import { NavLink, Outlet, useLocation, useNavigate } from "react-router"
import { findRoute } from "@/app/router"
import { getNavGroups } from "@/app/router/route-manifest"
import { ThemeToggle } from "@/features/preferences"
import { useLogout } from "@/features/session"
import { cn } from "@/shared/lib/utils"
import { Avatar } from "@/shared/ui/avatar"
import { Button } from "@/shared/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/shared/ui/dropdown-menu"

const NAV_GROUPS = getNavGroups()

const navItemClass = ({ isActive }: { isActive: boolean }) =>
  cn(
    "flex h-8 items-center gap-2.5 rounded-md px-2.5 text-sm transition-colors duration-150",
    isActive ? "bg-selected font-medium text-foreground" : "text-muted-foreground hover:bg-accent hover:text-foreground",
  )

function BrandMark() {
  return (
    <span className="flex size-7 items-center justify-center rounded-md bg-primary text-primary-foreground">
      <MessagesSquare className="size-4" aria-hidden />
    </span>
  )
}

/**
 * 应用壳（对齐 OpenModel：内容区之上不设顶栏，壳层职责全部落在侧栏）。
 * 侧栏：品牌 + 新建计划 + 由路由清单派生的分组导航 + 底部账号 / 主题；页面标题是页面自己的 h1。
 * 窄屏：侧栏收起为顶部窄条 + 横向导航。
 */
export function AppShell() {
  const navigate = useNavigate()
  const location = useLocation()
  const logout = useLogout()
  const pageTitle = findRoute(location.pathname)?.title ?? "面试 Copilot"

  async function handleLogout() {
    await logout.mutateAsync().catch(() => undefined)
    navigate("/login")
  }

  const accountMenu = (trigger: React.ReactNode, align: "start" | "end") => (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>{trigger}</DropdownMenuTrigger>
      <DropdownMenuContent align={align} className="w-48">
        <DropdownMenuItem onClick={() => navigate("/applicant/profile")}>
          <UserRound />
          个人设置
        </DropdownMenuItem>
        <DropdownMenuSeparator />
        <DropdownMenuItem destructive onClick={handleLogout}>
          <LogOut />
          退出登录
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )

  return (
    <div className="flex min-h-screen bg-background">
      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r border-border bg-sidebar md:flex">
        <NavLink to="/applicant/workspace" className="flex h-14 items-center gap-2.5 px-4">
          <BrandMark />
          <span className="text-sm font-semibold">面试 Copilot</span>
        </NavLink>
        <div className="px-3 pb-2">
          <Button asChild variant="outline" className="w-full justify-start">
            <NavLink to="/applicant/interview-plans?create=1">
              <Plus />
              新建计划
            </NavLink>
          </Button>
        </div>
        <nav className="flex flex-1 flex-col gap-5 overflow-y-auto px-3 py-2" aria-label="主导航">
          {NAV_GROUPS.map((group) => (
            <div key={group.key} className="flex flex-col gap-0.5">
              <div className="px-2.5 pb-1 text-xs font-medium text-faint-foreground">{group.label}</div>
              {group.items.map(({ path, title, icon: Icon }) => (
                <NavLink key={path} to={path} className={navItemClass}>
                  <Icon className="size-4" aria-hidden />
                  {title}
                </NavLink>
              ))}
            </div>
          ))}
        </nav>
        <div className="flex items-center gap-1 border-t border-border p-2">
          {accountMenu(
            <button
              type="button"
              className="flex min-w-0 flex-1 cursor-pointer items-center gap-2.5 rounded-md p-1.5 text-left transition-colors duration-150 hover:bg-accent"
              aria-label="账号菜单"
            >
              <Avatar name="求职者" className="size-7" />
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-medium">个人账号</span>
                <span className="block text-xs text-muted-foreground">求职者</span>
              </span>
            </button>,
            "start",
          )}
          <ThemeToggle />
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        {/* 窄屏：顶部窄条（品牌 + 当前页 + 主题 / 账号）+ 横向导航 */}
        <header className="sticky top-0 z-20 flex h-12 items-center gap-2 border-b border-border bg-background px-3 md:hidden">
          <NavLink to="/applicant/workspace" aria-label="工作台">
            <BrandMark />
          </NavLink>
          <span className="min-w-0 flex-1 truncate text-sm font-medium">{pageTitle}</span>
          <ThemeToggle />
          {accountMenu(
            <button type="button" className="cursor-pointer rounded-full" aria-label="账号菜单">
              <Avatar name="求职者" className="size-7" />
            </button>,
            "end",
          )}
        </header>
        <nav
          className="flex gap-1 overflow-x-auto border-b border-border bg-background px-3 py-2 md:hidden"
          aria-label="主导航"
        >
          {NAV_GROUPS.flatMap((group) => group.items).map(({ path, title }) => (
            <NavLink key={path} to={path} className={(state) => cn(navItemClass(state), "shrink-0 whitespace-nowrap")}>
              {title}
            </NavLink>
          ))}
        </nav>

        <main className="min-w-0 flex-1">
          {/* key 按路径重挂载，让页面切换的上浮淡入每次重放；内容区限宽 1520px */}
          <div key={location.pathname} className="mx-auto w-full max-w-[1520px] animate-page-in">
            {/* 页面 chunk 加载期间保留侧栏，只让内容区留空 */}
            <Suspense fallback={null}>
              <Outlet />
            </Suspense>
          </div>
        </main>
      </div>
    </div>
  )
}
