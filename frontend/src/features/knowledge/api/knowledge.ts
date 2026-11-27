import { keepPreviousData, useQuery } from "@tanstack/react-query"
import { api, useInvalidatingMutation } from "@/shared/api"

export type KnowledgeItem = {
  item_id?: number
  id?: number
  title: string
  content?: string
  category?: string | null
  tech_tag?: string | null
  role_tag?: string | null
  difficulty?: string | null
  enabled?: boolean
}

export type KnowledgeBody = { title: string; content: string; category: string | null; tech_tag: string | null }
export type ImportResult = { created: number; updated: number; skipped: number; failed: number }

export const knowledgeApi = {
  search: (q: string) => {
    const params = new URLSearchParams()
    if (q) params.set("q", q)
    return api.get<{ items: KnowledgeItem[] }>(`/api/knowledge?${params}`)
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
    select: (res) => res.items,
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
