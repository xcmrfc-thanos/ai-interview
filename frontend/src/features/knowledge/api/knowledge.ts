import { keepPreviousData, useQuery } from "@tanstack/react-query"
import { api, asList, firstText, useInvalidatingMutation } from "@/shared/api"

export type KnowledgeItem = {
  item_id: number | null
  title: string
  question: string
  standard_answer: string
  /** 列表摘要：参考答案 → 核心结论 → 问题 */
  summary: string
  category: string | null
  tech_tags: string[]
}

/** 与两个后端的知识条目字段一致（标题 / 问题 / 参考答案 / 分类 / 技术标签数组）。 */
export type KnowledgeBody = {
  title: string
  question: string
  standard_answer: string | null
  category: string | null
  tech_tags: string[]
}

type Raw = Record<string, unknown>

function normalizeItem(raw: Raw): KnowledgeItem {
  const id = raw.item_id ?? raw.id
  return {
    item_id: id == null ? null : Number(id),
    title: firstText(raw, "title"),
    question: firstText(raw, "question"),
    standard_answer: firstText(raw, "standard_answer"),
    summary: firstText(raw, "standard_answer", "core_conclusion", "question"),
    category: firstText(raw, "category") || null,
    tech_tags: asList(raw.tech_tags),
  }
}
export type ImportResult = { created: number; updated: number; skipped: number; failed: number }

export const knowledgeApi = {
  search: (q: string) => {
    const params = new URLSearchParams()
    if (q) params.set("q", q)
    return api.get<{ items: Raw[] }>(`/api/knowledge?${params}`)
  },
  create: (body: KnowledgeBody) => api.post("/api/knowledge", body),
  update: (id: number, body: KnowledgeBody) => api.patch(`/api/knowledge/${id}`, body),
  import: (file: File) => {
    const data = new FormData()
    data.set("file", file)
    return api.upload<{ result: ImportResult }>("/api/knowledge/import", data)
  },
  rebuildIndex: () => api.post<{ checked: number; message?: string }>("/api/knowledge/rebuild-index"),
}

export const useKnowledge = (q: string) =>
  useQuery({
    queryKey: ["knowledge", q],
    queryFn: () => knowledgeApi.search(q),
    select: (res) => (res.items ?? []).map(normalizeItem),
    placeholderData: keepPreviousData,
  })

export const useSaveKnowledge = () =>
  useInvalidatingMutation(
    ({ id, body }: { id: number | null; body: KnowledgeBody }) =>
      id != null ? knowledgeApi.update(id, body) : knowledgeApi.create(body),
    ["knowledge"],
  )

export const useImportKnowledge = () => useInvalidatingMutation(knowledgeApi.import, ["knowledge"])

export const useRebuildKnowledgeIndex = () => useInvalidatingMutation(knowledgeApi.rebuildIndex, ["knowledge"])
