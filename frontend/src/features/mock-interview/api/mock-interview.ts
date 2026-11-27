import { useMutation } from "@tanstack/react-query"
import { api, asList, asNumberRecord } from "@/shared/api"

export type MockTurn = {
  turn_id: number
  turn_number: number
  question?: string
  answer?: string
  scores: Record<string, number>
  strengths: string[]
  improvements: string[]
  status?: string
}

export type MockInterview = {
  mock_interview_id: number
  plan_id: number
  status: "running" | "completed" | "ended"
  current_turn_number: number
  question_count?: number
  /** 当前待答题目文本（已归一：Flask 返回题目对象，Java 不返回，由未作答的轮次推导） */
  current_question: string
  turns: MockTurn[]
}

export type Evaluation = {
  scores: Record<string, number>
  strengths: string[]
  improvements: string[]
  fact_risks: string[]
  reference_points: string[]
  retryable?: boolean
}

type Raw = Record<string, unknown>

function normalizeTurn(raw: Raw): MockTurn {
  return {
    ...(raw as unknown as MockTurn),
    question: typeof raw.question === "string" ? raw.question : undefined,
    scores: asNumberRecord(raw.scores),
    strengths: asList(raw.strengths),
    improvements: asList(raw.improvements),
  }
}

function questionText(value: unknown): string {
  if (typeof value === "string") return value
  if (value && typeof value === "object" && typeof (value as Raw).question === "string") {
    return (value as Raw).question as string
  }
  return ""
}

export function normalizeInterview(raw: Raw): MockInterview {
  const turns = Array.isArray(raw.turns) ? (raw.turns as Raw[]).map(normalizeTurn) : []
  const pending = [...turns].reverse().find((turn) => !turn.answer)
  return {
    ...(raw as unknown as MockInterview),
    turns,
    current_question: questionText(raw.current_question) || pending?.question || "",
  }
}

export function normalizeEvaluation(raw: unknown): Evaluation {
  const value = (raw && typeof raw === "object" ? raw : {}) as Raw
  return {
    scores: asNumberRecord(value.scores),
    strengths: asList(value.strengths),
    improvements: asList(value.improvements),
    fact_risks: asList(value.fact_risks),
    reference_points: asList(value.reference_points),
    retryable: value.retryable === true,
  }
}


export const mockInterviewApi = {
  start: async (planId: number) => {
    const res = await api.post<{ interview: Raw }>("/api/mock-interviews", { plan_id: planId })
    return { interview: normalizeInterview(res.interview) }
  },
  answer: async (id: number, answer: string) => {
    const res = await api.post<{ evaluation: unknown; interview: Raw }>(`/api/mock-interviews/${id}/answers`, { answer })
    return { evaluation: normalizeEvaluation(res.evaluation), interview: normalizeInterview(res.interview) }
  },
  end: async (id: number) => {
    const res = await api.post<{ interview: Raw }>(`/api/mock-interviews/${id}/end`)
    return { interview: normalizeInterview(res.interview) }
  },
}

// 模拟面试是一次性会话流程：服务端响应即会话最新状态，由页面持有，不进共享查询缓存
export const useStartMockInterview = () => useMutation({ mutationFn: mockInterviewApi.start })
export const useAnswerMockInterview = () =>
  useMutation({ mutationFn: ({ id, answer }: { id: number; answer: string }) => mockInterviewApi.answer(id, answer) })
export const useEndMockInterview = () => useMutation({ mutationFn: mockInterviewApi.end })
