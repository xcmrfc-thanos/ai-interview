import { type ComponentType, lazy } from "react"

const CHUNK_ERROR = /Failed to fetch dynamically imported module|Importing a module script failed|error loading dynamically imported module/i

/**
 * 按命名导出懒加载页面。发版后旧标签页请求到已被替换的 chunk 哈希时，
 * 自动整页刷新一次（sessionStorage 记号防止循环刷新），成功加载后清除记号。
 */
export function lazyPage<M extends Record<string, unknown>, K extends keyof M & string>(
  loader: () => Promise<M>,
  exportName: K,
) {
  return lazy(async () => {
    const marker = `chunk-reload:${exportName}`
    try {
      const module = await loader()
      sessionStorage.removeItem(marker)
      return { default: module[exportName] as ComponentType }
    } catch (error) {
      if (error instanceof Error && CHUNK_ERROR.test(error.message) && !sessionStorage.getItem(marker)) {
        sessionStorage.setItem(marker, "1")
        window.location.reload()
        return new Promise<never>(() => {})
      }
      throw error
    }
  })
}
