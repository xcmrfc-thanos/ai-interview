import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ApiError, api, backoffInterval, useInvalidatingMutation } from "@/shared/api"

export type Resume = {
  resume_id: number
  filename: string
  upload_date?: string
  file_url?: string
  status?: string
  analysis_status?: string
  analysis_error?: string
  keywords?: string[]
}

export type Suggestion = { suggestion_id: string; original?: string; rewritten?: string; reason?: string }
export type Optimization = {
  optimization_id: number
  status: string
  matches?: string[]
  gaps?: string[]
  keywords?: string[]
  suggestions?: Suggestion[]
  confirmed_suggestion_ids?: string[]
}

export const resumesApi = {
  list: () => api.get<{ resumes: Resume[] }>("/api/resumes"),
  upload: (file: File) => {
    const data = new FormData()
    data.set("file", file)
    data.set("storage_name", file.name)
    return api.upload("/api/resumes", data)
  },
  latestOptimization: async (planId: string): Promise<Optimization | null> => {
    try {
      return (await api.get<{ optimization: Optimization }>(`/api/resume-optimizations/latest?plan_id=${planId}`))
        .optimization
    } catch (error) {
      // 还没有生成过优化结果：后端返回 404，按「无数据」处理而不是报错
      if (error instanceof ApiError && error.status === 404) return null
      throw error
    }
  },
  createOptimization: (planId: string) =>
    api.post<{ optimization: Optimization }>("/api/resume-optimizations", { plan_id: Number(planId) }),
  confirmSuggestion: (optimizationId: number, suggestionId: string) =>
    api.post(`/api/resume-optimizations/${optimizationId}/suggestions/${suggestionId}/confirm`),
}

const isAnalyzing = (resumes: Resume[] | undefined) =>
  !!resumes?.some((r) => r.analysis_status === "pending" || r.analysis_status === "running")

/** 简历列表；有解析中的简历时按退避间隔轮询（2.5s 起，封顶 10s）。 */
export const useResumes = () =>
  useQuery({
    queryKey: ["resumes"],
    queryFn: resumesApi.list,
    select: (res) => res.resumes,
    refetchInterval: (query) =>
      backoffInterval(isAnalyzing(query.state.data?.resumes), query.state.dataUpdateCount, { initialMs: 2500 }),
  })

export const useUploadResume = () => useInvalidatingMutation(resumesApi.upload, ["resumes"])

const optimizationKey = (planId: string | null) => ["resume-optimizations", planId] as const

export const useLatestOptimization = (planId: string | null) =>
  useQuery({
    queryKey: optimizationKey(planId),
    queryFn: () => resumesApi.latestOptimization(planId!),
    enabled: !!planId,
  })

export const useCreateOptimization = (planId: string | null) => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => resumesApi.createOptimization(planId!),
    onSuccess: (res) => queryClient.setQueryData(optimizationKey(planId), res.optimization),
  })
}

export const useConfirmSuggestion = (planId: string | null) => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ optimizationId, suggestionId }: { optimizationId: number; suggestionId: string }) =>
      resumesApi.confirmSuggestion(optimizationId, suggestionId),
    // 直接补丁缓存，确认状态即时可见，无需重拉
    onSuccess: (_res, { suggestionId }) =>
      queryClient.setQueryData<Optimization | null>(optimizationKey(planId), (old) => {
        if (!old) return old
        const ids = old.confirmed_suggestion_ids ?? []
        return ids.includes(suggestionId) ? old : { ...old, confirmed_suggestion_ids: [...ids, suggestionId] }
      }),
  })
}
