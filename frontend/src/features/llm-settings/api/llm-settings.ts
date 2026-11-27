import { useQuery } from "@tanstack/react-query"
import { api, useInvalidatingMutation } from "@/shared/api"

export type LlmSettings = {
  provider: string
  base_url: string
  model: string
  copilot_model: string
  think_model: string
  has_api_key: boolean
  api_key_masked: string
  api_key_source: "database" | "environment" | "none"
  updated_at: string | null
  /** 只有管理员能修改（全站共用一份配置，持有服务端 API Key） */
  can_edit?: boolean
}

export const llmSettingsApi = {
  get: () => api.get<{ config: LlmSettings }>("/api/settings/llm"),
  save: (body: Record<string, string | boolean>) => api.put("/api/settings/llm", body),
}

const key = ["settings", "llm"] as const

export const useLlmSettings = () => useQuery({ queryKey: key, queryFn: llmSettingsApi.get, select: (res) => res.config })

/** 保存后重拉配置：密钥掩码与来源以服务端为准。 */
export const useSaveLlmSettings = () => useInvalidatingMutation(llmSettingsApi.save, key)
