import { keepPreviousData, useQuery } from "@tanstack/react-query"
import { api, asList, asNumberRecord, useInvalidatingMutation } from "@/shared/api"

export type ReviewSummary = {
  review_id: number
  plan_id?: number
  source_type: string
  source_id?: number
  summary?: string
  created_at?: string
}

export type Review = {
  review_id: number
  source_type: string
  summary?: string
  question_categories: string[]
  scores: { technical?: number; expression?: number; preparation?: number }
  fact_risks: string[]
  expression_issues: string[]
  weak_topics: string[]
  next_actions: string[]
  diagnostics: string[]
}

const LIST_FIELDS = [
  "question_categories",
  "fact_risks",
  "expression_issues",
  "weak_topics",
  "next_actions",
  "diagnostics",
] as const

/** Java 端把列表与评分以 JSON 字符串原样返回，这里统一解析为数组 / 对象。 */
export function normalizeReview(raw: Record<string, unknown>): Review {
  const review = { ...raw, scores: asNumberRecord(raw.scores) } as Record<string, unknown>
  for (const field of LIST_FIELDS) review[field] = asList(raw[field])
  return review as unknown as Review
}

export type GenerateReviewBody = { source_type: "copilot" | "mock"; source_id: number }

export const reviewsApi = {
  list: (sourceType: string) => {
    const params = new URLSearchParams()
    if (sourceType) params.set("source_type", sourceType)
    return api.get<{ reviews: ReviewSummary[] }>(`/api/reviews?${params}`)
  },
  get: (id: string) => api.get<{ review: Record<string, unknown> }>(`/api/reviews/${id}`),
  generate: (body: GenerateReviewBody) => api.post("/api/reviews/generate", body),
}

export const useReviews = (sourceType: string) =>
  useQuery({
    queryKey: ["reviews", "list", sourceType],
    queryFn: () => reviewsApi.list(sourceType),
    select: (res) => res.reviews,
    placeholderData: keepPreviousData,
  })

export const useReview = (id: string | undefined) =>
  useQuery({
    queryKey: ["reviews", "detail", id],
    queryFn: () => reviewsApi.get(id!),
    select: (res) => normalizeReview(res.review),
    enabled: !!id,
  })

/** 由实时辅助 / 模拟面试会话生成复盘；成功后复盘列表自动失效重拉。 */
export const useGenerateReview = () => useInvalidatingMutation(reviewsApi.generate, ["reviews"])
