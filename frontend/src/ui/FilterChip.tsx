import type { ButtonHTMLAttributes, ReactNode } from "react";
import { cn } from "../lib/cn";

export interface FilterChipProps extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, "onChange"> {
  pressed: boolean;
  onPressedChange: (pressed: boolean) => void;
  children: ReactNode;
}

/** Toggle chip for filters and categories. Uses aria-pressed; colour is never the only signal (selected chips also change weight). */
export function FilterChip({ pressed, onPressedChange, className, children, ...rest }: FilterChipProps) {
  return (
    <button
      type="button"
      aria-pressed={pressed}
      onClick={() => onPressedChange(!pressed)}
      className={cn(
        "inline-flex min-h-11 items-center rounded-full border px-4 text-small transition-colors duration-150",
        pressed
          ? "border-accent bg-accent-soft font-semibold text-accent"
          : "border-line-input bg-surface font-medium text-ink hover:bg-surface-muted",
        className,
      )}
      {...rest}
    >
      {children}
    </button>
  );
}
