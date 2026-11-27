import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { API_BASE, ApiError, api, backoffInterval, firstText, useInvalidatingMutation } from "@/shared/api"

export type AnalysisStatus = "pending" | "analyzing" | "completed" | "failed"

export type Resume = {
  resume_id: number
  filename: string
  upload_date?: string
  /** 可在浏览器打开的下载地址（/uploads/<存储文件名>）；后端返回的 file_url 是服务器磁盘路径，不能直接当链接 */
  download_url: string | null
  status?: string
  analysis_status: AnalysisStatus | string
  analysis_error?: string
  keywords: string[]
}

type Raw = Record<string, unknown>

function normalizeResume(raw: Raw): Resume {
  const fileUrl = typeof raw.file_url === "string" ? raw.file_url : ""
  const storedName = fileUrl.split(/[\\/]/).pop() || (typeof raw.filename === "string" ? raw.filename : "")
  return {
    ...(raw as unknown as Resume),
    resume_id: Number(raw.resume_id ?? raw.id),
    filename: String(raw.filename ?? storedName),
    download_url: storedName ? `${API_BASE}/uploads/${encodeURIComponent(storedName)}` : null,
    analysis_status: typeof raw.analysis_status === "string" ? raw.analysis_status : "pending",
    keywords: Array.isArray(raw.keywords) ? raw.keywords.map(String) : [],
  }
}

export type Suggestion = { suggestion_id: string; original: string; rewritten: string; reason: string }
export type Optimization = {
  optimization_id: number
  status: string
  matches?: string[]
  gaps?: string[]
  keywords?: string[]
  suggestions?: Suggestion[]
  confirmed_suggestion_ids?: string[]
}

/** 两个后端的建议字段名不同：Java original/rewritten/reason，Flask original_fact/candidate_text/rationale。 */
function normalizeOptimization(raw: Raw): Optimization {
  const suggestions = Array.isArray(raw.suggestions) ? (raw.suggestions as Raw[]) : []
  return {
    ...(raw as unknown as Optimization),
    suggestions: suggestions.map((s) => ({
      suggestion_id: String(s.suggestion_id ?? ""),
      original: firstText(s, "original", "original_fact"),
      rewritten: firstText(s, "rewritten", "candidate_text"),
      reason: firstText(s, "reason", "rationale"),
    })),
  }
}

export const resumesApi = {
  list: async () => {
    const res = await api.get<{ resumes: Raw[] }>("/api/resumes")
    return { resumes: (res.resumes ?? []).map(normalizeResume) }
  },
  upload: (file: File) => {
    const data = new FormData()
    data.set("file", file)
    data.set("storage_name", file.name)
    return api.upload("/api/resumes", data)
  },
  latestOptimization: async (planId: string): Promise<Optimization | null> => {
    try {
      const res = await api.get<{ optimization: Raw }>(`/api/resume-optimizations/latest?plan_id=${planId}`)
      return normalizeOptimization(res.optimization)
    } catch (error) {
      // 还没有生成过优化结果：后端返回 404，按「无数据」处理而不是报错
      if (error instanceof ApiError && error.status === 404) return null
      throw error
    }
  },
  createOptimization: async (planId: string) => {
    const res = await api.post<{ optimization: Raw }>("/api/resume-optimizations", { plan_id: Number(planId) })
    return { optimization: normalizeOptimization(res.optimization) }
  },
  confirmSuggestion: (optimizationId: number, suggestionId: string) =>
    api.post(`/api/resume-optimizations/${optimizationId}/suggestions/${suggestionId}/confirm`),
}

export const isResumeAnalyzing = (resume: Resume) =>
  resume.analysis_status === "pending" || resume.analysis_status === "analyzing"

const isAnalyzing = (resumes: Resume[] | undefined) => !!resumes?.some(isResumeAnalyzing)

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
