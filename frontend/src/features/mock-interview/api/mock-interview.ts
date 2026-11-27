import { useMutation } from "@tanstack/react-query"
import { api } from "@/shared/api"

export type MockTurn = {
  turn_id: number
  turn_number: number
  question?: string
  answer?: string
  scores?: Record<string, number>
  strengths?: string[]
  improvements?: string[]
  status?: string
}

export type MockInterview = {
  mock_interview_id: number
  plan_id: number
  status: "running" | "completed" | "ended"
  current_turn_number: number
  question_count?: number
  current_question?: string | null
  turns?: MockTurn[]
}

export type Evaluation = {
  scores?: Record<string, number>
  strengths?: string[]
  improvements?: string[]
  fact_risks?: string[]
  reference_points?: string[]
  retryable?: boolean
}


export const mockInterviewApi = {
  start: (planId: number) => api.post<{ interview: MockInterview }>("/api/mock-interviews", { plan_id: planId }),
  answer: (id: number, answer: string) =>
    api.post<{ evaluation: Evaluation; interview: MockInterview }>(`/api/mock-interviews/${id}/answers`, { answer }),
  end: (id: number) => api.post<{ interview: MockInterview }>(`/api/mock-interviews/${id}/end`),
}

// 模拟面试是一次性会话流程：服务端响应即会话最新状态，由页面持有，不进共享查询缓存
export const useStartMockInterview = () => useMutation({ mutationFn: mockInterviewApi.start })
export const useAnswerMockInterview = () =>
  useMutation({ mutationFn: ({ id, answer }: { id: number; answer: string }) => mockInterviewApi.answer(id, answer) })
export const useEndMockInterview = () => useMutation({ mutationFn: mockInterviewApi.end })
