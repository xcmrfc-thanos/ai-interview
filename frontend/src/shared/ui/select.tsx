import { ChevronDown } from "lucide-react"
import * as React from "react"
import { cn } from "@/shared/lib/utils"

/** 原生下拉框：与 Input 同高同描边同聚焦配方；原生控件自带键盘与读屏支持。 */
const Select = React.forwardRef<HTMLSelectElement, React.SelectHTMLAttributes<HTMLSelectElement>>(
  ({ className, children, ...props }, ref) => (
    <div className="relative">
      <select
        ref={ref}
        className={cn(
          "flex h-8 w-full appearance-none rounded-md border border-input bg-card pr-8 pl-2.5 text-sm transition-[border-color,box-shadow] duration-150 focus-visible:outline-hidden focus-visible:field-focus disabled:opacity-50",
          className,
        )}
        {...props}
      >
        {children}
      </select>
      <ChevronDown
        aria-hidden
        className="pointer-events-none absolute top-1/2 right-2.5 size-4 -translate-y-1/2 text-muted-foreground"
      />
    </div>
  ),
)
Select.displayName = "Select"

export { Select }
