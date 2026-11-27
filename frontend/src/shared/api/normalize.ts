/**
 * 响应归一化：两个后端对同一契约字段的落地不完全一致（例如 Java 把数组 / 对象列存成 JSON 字符串原样返回），
 * 功能切片的 api 层统一经这里归一，页面只面对一种形状。
 */

/** JSON 字符串 → 值；非字符串原样返回；解析失败返回 fallback。 */
export function parseJsonValue<T>(value: unknown, fallback: T): T | unknown {
  if (typeof value !== "string") return value ?? fallback
  const text = value.trim()
  if (!text) return fallback
  try {
    return JSON.parse(text)
  } catch {
    return fallback
  }
}

/** 字符串数组：接受数组或 JSON 字符串数组，元素一律转字符串并去空。 */
export function asList(value: unknown): string[] {
  const parsed = parseJsonValue(value, [])
  return Array.isArray(parsed) ? parsed.map((item) => String(item ?? "").trim()).filter(Boolean) : []
}

/** 数值字典（如评分 {technical: 80}）：接受对象或 JSON 字符串，只保留数值项。 */
export function asNumberRecord(value: unknown): Record<string, number> {
  const parsed = parseJsonValue(value, {})
  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) return {}
  const out: Record<string, number> = {}
  for (const [key, raw] of Object.entries(parsed as Record<string, unknown>)) {
    const num = typeof raw === "number" ? raw : Number(raw)
    if (Number.isFinite(num)) out[key] = num
  }
  return out
}

/** 依次取第一个非空字符串字段（兼容两个后端的不同字段名）。 */
export function firstText(source: Record<string, unknown>, ...keys: string[]): string {
  for (const key of keys) {
    const value = source[key]
    if (typeof value === "string" && value.trim()) return value
  }
  return ""
}
