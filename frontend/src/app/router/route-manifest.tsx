import type { ComponentType, LazyExoticComponent } from "react"
import {
  BookOpen,
  ClipboardCheck,
  Cpu,
  FileText,
  FolderKanban,
  LayoutDashboard,
  type LucideIcon,
  Settings,
} from "lucide-react"
import { lazyPage } from "./lazy-page"

/**
 * 路由清单：页面路由、侧栏导航、页面标题的唯一事实来源。
 * 路径与 docs/api-contract.md §0 SPA 页面路由一致，改路径须先改契约。
 */
export type RouteAccess = "public" | "applicant"
export type NavSection = "practice" | "assets" | "settings"

export type RouteDefinition = {
  path: string
  title: string
  access: RouteAccess
  nav?: { section: NavSection; icon: LucideIcon }
  component: LazyExoticComponent<ComponentType>
}

export const NAV_SECTIONS: { key: NavSection; label: string }[] = [
  { key: "practice", label: "实战" },
  { key: "assets", label: "资产" },
  { key: "settings", label: "设置" },
]

const landing = () => import("@/features/landing")
const session = () => import("@/features/session")
const workspace = () => import("@/features/workspace")
const plans = () => import("@/features/plans")
const copilot = () => import("@/features/copilot")
const mockInterview = () => import("@/features/mock-interview")
const resumes = () => import("@/features/resumes")
const knowledge = () => import("@/features/knowledge")
const reviews = () => import("@/features/reviews")
const profile = () => import("@/features/profile")
const llmSettings = () => import("@/features/llm-settings")

export const ROUTES: RouteDefinition[] = [
  { path: "/", title: "面试 Copilot", access: "public", component: lazyPage(landing, "HomePage") },
  { path: "/login", title: "登录", access: "public", component: lazyPage(session, "LoginPage") },
  { path: "/register", title: "注册", access: "public", component: lazyPage(session, "RegisterPage") },
  {
    path: "/applicant/workspace",
    title: "工作台",
    access: "applicant",
    nav: { section: "practice", icon: LayoutDashboard },
    component: lazyPage(workspace, "WorkspacePage"),
  },
  {
    path: "/applicant/interview-plans",
    title: "面试计划",
    access: "applicant",
    nav: { section: "practice", icon: FolderKanban },
    component: lazyPage(plans, "PlanListPage"),
  },
  {
    path: "/applicant/interview-plans/:planId",
    title: "计划详情",
    access: "applicant",
    component: lazyPage(plans, "PlanDetailPage"),
  },
  { path: "/applicant/copilot", title: "实时辅助", access: "applicant", component: lazyPage(copilot, "CopilotPage") },
  {
    path: "/applicant/mock-interview",
    title: "模拟面试",
    access: "applicant",
    component: lazyPage(mockInterview, "MockInterviewPage"),
  },
  {
    path: "/applicant/resumes",
    title: "简历中心",
    access: "applicant",
    nav: { section: "assets", icon: FileText },
    component: lazyPage(resumes, "ResumeManagePage"),
  },
  {
    path: "/applicant/resume-optimize",
    title: "简历优化",
    access: "applicant",
    component: lazyPage(resumes, "ResumeOptimizePage"),
  },
  {
    path: "/applicant/knowledge",
    title: "知识库",
    access: "applicant",
    nav: { section: "assets", icon: BookOpen },
    component: lazyPage(knowledge, "KnowledgePage"),
  },
  {
    path: "/applicant/reviews",
    title: "复盘",
    access: "applicant",
    nav: { section: "assets", icon: ClipboardCheck },
    component: lazyPage(reviews, "ReviewListPage"),
  },
  {
    path: "/applicant/reviews/:reviewId",
    title: "复盘详情",
    access: "applicant",
    component: lazyPage(reviews, "ReviewDetailPage"),
  },
  {
    path: "/applicant/profile",
    title: "个人设置",
    access: "applicant",
    nav: { section: "settings", icon: Settings },
    component: lazyPage(profile, "ProfilePage"),
  },
  {
    path: "/applicant/llm-settings",
    title: "模型配置",
    access: "applicant",
    nav: { section: "settings", icon: Cpu },
    component: lazyPage(llmSettings, "LlmSettingsPage"),
  },
]

export type NavItem = { path: string; title: string; icon: LucideIcon }

/** 侧栏导航由清单派生，分组顺序见 NAV_SECTIONS。 */
export function getNavGroups(): { key: NavSection; label: string; items: NavItem[] }[] {
  return NAV_SECTIONS.map((section) => ({
    ...section,
    items: ROUTES.filter((route) => route.nav?.section === section.key).map((route) => ({
      path: route.path,
      title: route.title,
      icon: route.nav!.icon,
    })),
  }))
}
