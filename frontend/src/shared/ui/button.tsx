import { Slot } from "@radix-ui/react-slot"
import { type VariantProps, cva } from "class-variance-authority"
import { Loader2 } from "lucide-react"
import * as React from "react"
import { cn } from "@/shared/lib/utils"

// 按钮配方（对齐 OpenModel）：默认高 32px、按压 0.96 缩放反馈、只过渡颜色类属性；
// 每个视图只放一个填充主色动作，其余用 outline / secondary / ghost。
const buttonVariants = cva(
  "relative inline-flex items-center justify-center gap-1.5 whitespace-nowrap rounded-md font-medium select-none cursor-pointer transition-[color,background-color,border-color,opacity,scale] duration-150 ease-out disabled:pointer-events-none disabled:opacity-50 active:scale-[0.96] [&_svg]:shrink-0 [&_svg]:pointer-events-none",
  {
    variants: {
      variant: {
        default: "bg-primary text-primary-foreground border border-primary-border hover:bg-primary-hover",
        destructive:
          "bg-destructive text-destructive-foreground border border-destructive-border hover:bg-destructive-hover",
        secondary: "bg-secondary text-secondary-foreground hover:bg-secondary-hover",
        outline: "bg-card text-foreground border border-input hover:bg-accent",
        ghost: "bg-transparent text-foreground hover:bg-accent",
        link: "text-primary-text underline-offset-4 hover:underline active:opacity-70",
        /** 兼容别名：旧「渐变主 CTA」= 主色填充 */
        gradient: "bg-primary text-primary-foreground border border-primary-border hover:bg-primary-hover",
        /** 兼容别名：旧「浅主色」= 次级按钮 + 主色语气 */
        subtle: "bg-primary-soft text-primary-text hover:bg-primary-soft hover:brightness-95",
      },
      size: {
        sm: "h-7 px-2.5 text-xs [&_svg:not([class*=size-])]:size-3.5",
        default: "h-8 px-3 text-sm [&_svg:not([class*=size-])]:size-4",
        lg: "h-9 px-3.5 text-sm [&_svg:not([class*=size-])]:size-4",
        icon: "size-8 [&_svg:not([class*=size-])]:size-4",
      },
    },
    defaultVariants: { variant: "default", size: "default" },
  },
)

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {
  asChild?: boolean
  /** 提交中：转圈图标并禁用（asChild 时忽略） */
  loading?: boolean
}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, asChild = false, loading = false, disabled, children, ...props }, ref) => {
    const Comp = asChild ? Slot : "button"
    return (
      <Comp
        className={cn(buttonVariants({ variant, size, className }))}
        ref={ref}
        disabled={disabled || loading}
        {...props}
      >
        {loading && !asChild ? (
          <>
            <Loader2 className="animate-spin" aria-hidden />
            {children}
          </>
        ) : (
          children
        )}
      </Comp>
    )
  },
)
Button.displayName = "Button"

export { Button, buttonVariants }
