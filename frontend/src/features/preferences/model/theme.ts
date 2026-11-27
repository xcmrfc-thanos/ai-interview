import { useEffect, useSyncExternalStore } from "react"

export type ThemePreference = "light" | "dark" | "system"

const STORAGE_KEY = "theme"
const DARK_QUERY = "(prefers-color-scheme: dark)"
const listeners = new Set<() => void>()

function read(): ThemePreference {
  try {
    const stored = localStorage.getItem(STORAGE_KEY)
    if (stored === "light" || stored === "dark" || stored === "system") return stored
  } catch {
    // 隐私模式下不可用：按跟随系统处理
  }
  return "system"
}

let preference: ThemePreference = read()

/** 切换 .dark；切换瞬间禁用过渡一帧，避免每个元素按各自时长渐变造成拖影。 */
function apply(pref: ThemePreference) {
  const dark = pref === "dark" || (pref === "system" && window.matchMedia(DARK_QUERY).matches)
  const kill = document.createElement("style")
  kill.textContent = "*,*::before,*::after{transition:none !important}"
  document.head.appendChild(kill)
  document.documentElement.classList.toggle("dark", dark)
  void getComputedStyle(document.documentElement).opacity
  requestAnimationFrame(() => kill.remove())
}

export function setThemePreference(next: ThemePreference) {
  preference = next
  try {
    localStorage.setItem(STORAGE_KEY, next)
  } catch {
    // 忽略
  }
  apply(next)
  listeners.forEach((notify) => {
    notify()
  })
}

function subscribe(notify: () => void) {
  listeners.add(notify)
  return () => listeners.delete(notify)
}

/** 当前主题偏好；跟随系统时监听系统深浅色变化并即时应用。 */
export function useThemePreference(): ThemePreference {
  const current = useSyncExternalStore(subscribe, () => preference)
  useEffect(() => {
    if (current !== "system") return
    const media = window.matchMedia(DARK_QUERY)
    const onChange = () => apply("system")
    media.addEventListener("change", onChange)
    return () => media.removeEventListener("change", onChange)
  }, [current])
  return current
}
