import { Suspense, lazy, useEffect } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router";
import { AppShell } from "@/components/app-shell";
import { Toaster } from "@/components/ui/toast";
import { useAuth } from "@/stores/auth";
// 页面按路由懒加载：首屏只下载当前页的 chunk，Copilot/模拟面试等重页面不再进入入口包
const HomePage = lazy(() => import("@/pages/home").then((m) => ({ default: m.HomePage })));
const LoginPage = lazy(() => import("@/pages/login").then((m) => ({ default: m.LoginPage })));
const RegisterPage = lazy(() => import("@/pages/register").then((m) => ({ default: m.RegisterPage })));
const WorkspacePage = lazy(() => import("@/pages/workspace").then((m) => ({ default: m.WorkspacePage })));
const PlanListPage = lazy(() => import("@/pages/plan-list").then((m) => ({ default: m.PlanListPage })));
const PlanDetailPage = lazy(() => import("@/pages/plan-detail").then((m) => ({ default: m.PlanDetailPage })));
const CopilotPage = lazy(() => import("@/pages/copilot").then((m) => ({ default: m.CopilotPage })));
const MockInterviewPage = lazy(() => import("@/pages/mock-interview").then((m) => ({ default: m.MockInterviewPage })));
const ResumeManagePage = lazy(() => import("@/pages/resume-manage").then((m) => ({ default: m.ResumeManagePage })));
const ResumeOptimizePage = lazy(() => import("@/pages/resume-optimize").then((m) => ({ default: m.ResumeOptimizePage })));
const KnowledgePage = lazy(() => import("@/pages/knowledge").then((m) => ({ default: m.KnowledgePage })));
const ReviewListPage = lazy(() => import("@/pages/review-list").then((m) => ({ default: m.ReviewListPage })));
const ReviewDetailPage = lazy(() => import("@/pages/review-detail").then((m) => ({ default: m.ReviewDetailPage })));
const ProfilePage = lazy(() => import("@/pages/profile").then((m) => ({ default: m.ProfilePage })));
const LlmSettingsPage = lazy(() => import("@/pages/llm-settings").then((m) => ({ default: m.LlmSettingsPage })));

function RequireAuth({ children }: { children: React.ReactNode }) {
  const { role, checked, checkRole } = useAuth();
  useEffect(() => {
    if (!checked) void checkRole();
  }, [checked, checkRole]);
  if (!checked) return null;
  if (role !== "applicant") return <Navigate to="/login" replace />;
  return children;
}

// 路由表 = docs/api-contract.md §0 SPA 页面路由
export function App() {
  return (
    <BrowserRouter>
      <Toaster />
      <Suspense fallback={null}>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route
            element={
              <RequireAuth>
                <AppShell />
              </RequireAuth>
            }
          >
            <Route path="/applicant/workspace" element={<WorkspacePage />} />
            <Route path="/applicant/interview-plans" element={<PlanListPage />} />
            <Route path="/applicant/interview-plans/:planId" element={<PlanDetailPage />} />
            <Route path="/applicant/copilot" element={<CopilotPage />} />
            <Route path="/applicant/mock-interview" element={<MockInterviewPage />} />
            <Route path="/applicant/resumes" element={<ResumeManagePage />} />
            <Route path="/applicant/resume-optimize" element={<ResumeOptimizePage />} />
            <Route path="/applicant/knowledge" element={<KnowledgePage />} />
            <Route path="/applicant/reviews" element={<ReviewListPage />} />
            <Route path="/applicant/reviews/:reviewId" element={<ReviewDetailPage />} />
            <Route path="/applicant/profile" element={<ProfilePage />} />
            <Route path="/applicant/llm-settings" element={<LlmSettingsPage />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Suspense>
    </BrowserRouter>
  );
}
