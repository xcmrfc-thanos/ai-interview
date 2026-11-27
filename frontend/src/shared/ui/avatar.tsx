import { cn } from "@/shared/lib/utils"

/** 公司 / 用户首字头像：中性底 + 墨色字，随主题 token 切换，不与品牌色和状态色抢视觉。 */
export function Avatar({ name, className }: { name: string; className?: string }) {
  const text = String(name || "").trim() || "?"
  const char = [...text][0].toUpperCase()
  return (
    <span
      aria-hidden
      className={cn(
        "flex size-9 shrink-0 items-center justify-center rounded-md border border-border bg-muted text-sm font-semibold text-foreground select-none",
        className,
      )}
    >
      {char}
    </span>
  )
}
