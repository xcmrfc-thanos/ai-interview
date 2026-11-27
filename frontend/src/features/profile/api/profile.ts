import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { api, useInvalidatingMutation } from "@/shared/api"

export type UserProfile = {
  full_name?: string
  email?: string
  phone?: string
  expected_position?: string
  expected_salary?: number | string
  work_years?: number | string
}

export type VoiceProfile = {
  available: boolean
  audio_url?: string | null
  original_filename?: string | null
  updated_at?: string | null
}

export const profileApi = {
  get: () => api.get<{ user: UserProfile }>("/api/users"),
  update: (body: Record<string, string>) => api.post("/api/users/update", body),
  voice: () => api.get<{ voice_profile: VoiceProfile }>("/api/users/voice-profile"),
  uploadVoice: (file: File) => {
    const data = new FormData()
    data.set("audio", file)
    return api.upload<{ voice_profile: VoiceProfile }>("/api/users/voice-profile", data)
  },
  deleteVoice: () => api.delete<{ voice_profile: VoiceProfile }>("/api/users/voice-profile"),
}

const keys = { user: ["profile", "user"] as const, voice: ["profile", "voice"] as const }

export const useProfile = () => useQuery({ queryKey: keys.user, queryFn: profileApi.get, select: (res) => res.user })

export const useVoiceProfile = () =>
  useQuery({ queryKey: keys.voice, queryFn: profileApi.voice, select: (res) => res.voice_profile })

export const useUpdateProfile = () => useInvalidatingMutation(profileApi.update, keys.user)

/** 声纹上传 / 删除的响应即最新档案，直接写回缓存。 */
function useVoiceMutation<TVariables>(mutationFn: (variables: TVariables) => Promise<{ voice_profile: VoiceProfile }>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn,
    onSuccess: (res) => queryClient.setQueryData(keys.voice, res),
  })
}

export const useUploadVoice = () => useVoiceMutation(profileApi.uploadVoice)
export const useDeleteVoice = () => useVoiceMutation(profileApi.deleteVoice)
