import * as React from "react";
import { cn } from "@/shared/lib/utils";

const Textarea = React.forwardRef<HTMLTextAreaElement, React.TextareaHTMLAttributes<HTMLTextAreaElement>>(
  ({ className, ...props }, ref) => (
    <textarea
      ref={ref}
      className={cn(
        "flex min-h-20 w-full rounded-md border border-input bg-card px-2.5 py-2 text-sm leading-relaxed transition-[border-color,box-shadow] duration-150 placeholder:text-placeholder focus-visible:outline-hidden focus-visible:field-focus aria-invalid:border-destructive-border disabled:opacity-50",
        className,
      )}
      {...props}
    />
  ),
);
Textarea.displayName = "Textarea";

export { Textarea };
