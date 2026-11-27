import { keepPreviousData, useQuery } from "@tanstack/react-query"
import { api, useInvalidatingMutation } from "@/shared/api"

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
  question_categories?: string[]
  scores?: { technical?: number; expression?: number; preparation?: number }
  fact_risks?: string[]
  expression_issues?: string[]
  weak_topics?: string[]
  next_actions?: string[]
  diagnostics?: string[]
}

export type GenerateReviewBody = { source_type: "copilot" | "mock"; source_id: number }

export const reviewsApi = {
  list: (sourceType: string) => {
    const params = new URLSearchParams()
    if (sourceType) params.set("source_type", sourceType)
    return api.get<{ reviews: ReviewSummary[] }>(`/api/reviews?${params}`)
  },
  get: (id: string) => api.get<{ review: Review }>(`/api/reviews/${id}`),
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
    select: (res) => res.review,
    enabled: !!id,
  })

/** 由实时辅助 / 模拟面试会话生成复盘；成功后复盘列表自动失效重拉。 */
export const useGenerateReview = () => useInvalidatingMutation(reviewsApi.generate, ["reviews"])
