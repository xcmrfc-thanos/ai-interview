import { Monitor, Moon, Sun } from "lucide-react"
import { Button } from "@/shared/ui/button"
import { type ThemePreference, setThemePreference, useThemePreference } from "../model/theme"

const ORDER: ThemePreference[] = ["system", "light", "dark"]
const META: Record<ThemePreference, { icon: typeof Sun; label: string }> = {
  system: { icon: Monitor, label: "跟随系统" },
  light: { icon: Sun, label: "浅色" },
  dark: { icon: Moon, label: "深色" },
}

/** 三档主题切换：跟随系统 → 浅色 → 深色 循环。 */
export function ThemeToggle() {
  const preference = useThemePreference()
  const next = ORDER[(ORDER.indexOf(preference) + 1) % ORDER.length]
  const { icon: Icon, label } = META[preference]
  return (
    <Button
      variant="ghost"
      size="icon"
      title={`主题：${label}`}
      aria-label={`当前主题：${label}，点击切换为${META[next].label}`}
      onClick={() => setThemePreference(next)}
    >
      <Icon />
    </Button>
  )
}
