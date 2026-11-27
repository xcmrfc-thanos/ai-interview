import { useQuery } from "@tanstack/react-query"
import { api, backoffInterval, useInvalidatingMutation } from "@/shared/api"
import type { PackSectionKey, Plan } from "../lib/plan"

export type CreatePlanBody = {
  company_name: string
  position_name: string
  job_description: string
  level?: string
  tech_tags: string[]
  /** 关联的简历：准备包 / 实时辅助 / 模拟面试 / 简历优化都以它为事实来源 */
  resume_id?: number
}

export const plansApi = {
  list: () => api.get<{ plans: Plan[] }>("/api/interview-plans"),
  get: (id: number) => api.get<{ plan: Plan }>(`/api/interview-plans/${id}`),
  create: (body: CreatePlanBody) =>
    api.post<{ plan: Plan; next_action?: string; warning?: { code: string; message: string } }>(
      "/api/interview-plans",
      body,
    ),
  update: (id: number, changes: Partial<CreatePlanBody>) => api.patch<{ plan: Plan }>(`/api/interview-plans/${id}`, changes),
  generatePack: (id: number) => api.post(`/api/interview-plans/${id}/preparation`),
  regenerateSection: (id: number, packId: number, field: PackSectionKey) =>
    api.post(`/api/interview-plans/${id}/preparation/${packId}/sections/${field}/regenerate`),
  confirmPack: (id: number, packId: number) => api.post(`/api/interview-plans/${id}/preparation/${packId}/confirm`),
  updatePack: (id: number, packId: number, changes: Partial<Record<PackSectionKey, string>>) =>
    api.patch(`/api/interview-plans/${id}/preparation/${packId}`, changes),
}

const planKeys = {
  all: ["plans"] as const,
  detail: (id: number) => ["plans", id] as const,
}

export function isPlanGenerating(plan: Plan | undefined): boolean {
  return plan?.preparation_status === "generating" || (!plan?.packs?.length && plan?.status === "generating")
}

export const usePlans = () =>
  useQuery({ queryKey: planKeys.all, queryFn: plansApi.list, select: (res) => res.plans })

/** 计划详情；准备包生成中按退避间隔轮询，生成结束自动停止。 */
export const usePlan = (id: number | null) =>
  useQuery({
    queryKey: planKeys.detail(id ?? 0),
    queryFn: () => plansApi.get(id!),
    select: (res) => res.plan,
    enabled: !!id,
    refetchInterval: (query) =>
      backoffInterval(isPlanGenerating(query.state.data?.plan), query.state.dataUpdateCount),
  })

export const useCreatePlan = () => useInvalidatingMutation(plansApi.create, planKeys.all)

/** 修改计划字段（如补关联简历）；成功后计划列表与详情一起失效重拉。 */
export const useUpdatePlan = (id: number) =>
  useInvalidatingMutation((changes: Partial<CreatePlanBody>) => plansApi.update(id, changes), planKeys.all)

export const useGeneratePack = (id: number) =>
  useInvalidatingMutation(() => plansApi.generatePack(id), planKeys.all)

export const useRegenerateSection = (id: number) =>
  useInvalidatingMutation(
    ({ packId, field }: { packId: number; field: PackSectionKey }) => plansApi.regenerateSection(id, packId, field),
    planKeys.all,
  )

export const useConfirmPack = (id: number) =>
  useInvalidatingMutation((packId: number) => plansApi.confirmPack(id, packId), planKeys.all)

export const useUpdatePack = (id: number) =>
  useInvalidatingMutation(
    ({ packId, changes }: { packId: number; changes: Partial<Record<PackSectionKey, string>> }) =>
      plansApi.updatePack(id, packId, changes),
    planKeys.all,
  )
