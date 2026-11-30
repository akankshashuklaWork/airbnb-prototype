import {
  Building2,
  Castle,
  Home,
  Hotel,
  LayoutGrid,
  Mountain,
  Tent,
  Trees,
  Warehouse,
  type LucideIcon,
} from "lucide-react";
import type { ButtonHTMLAttributes } from "react";
import { cn } from "../lib/cn";

/** Lucide icon for a property type. Unknown types fall back to a house, so new types from the facets still render. */
const ICONS: Record<string, LucideIcon> = {
  all: LayoutGrid,
  apartment: Building2,
  house: Home,
  cabin: Trees,
  loft: Warehouse,
  villa: Castle,
  condo: Hotel,
  cottage: Home,
  tent: Tent,
  mountain: Mountain,
};

export function categoryIcon(type: string): LucideIcon {
  return ICONS[type.trim().toLowerCase()] ?? Home;
}

export interface CategoryTabProps extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, "onChange"> {
  /** Property type key (e.g. "cabin"), or "all". Picks the icon only; the visible label is the children. */
  category: string;
  pressed: boolean;
  onPressedChange: (pressed: boolean) => void;
}

/**
 * Icon-above-label category button with an underline when selected (marketplace-style category strip).
 * Still a toggle button with aria-pressed; the selected tab also gets a heavier label and an underline,
 * so colour is never the only signal. The icon is decorative.
 */
export function CategoryTab({ category, pressed, onPressedChange, className, children, ...rest }: CategoryTabProps) {
  const Icon = categoryIcon(category);
  return (
    <button
      type="button"
      aria-pressed={pressed}
      onClick={() => onPressedChange(!pressed)}
      className={cn(
        "group flex min-h-16 min-w-16 shrink-0 flex-col items-center justify-center gap-1.5 border-b-2 px-3 pb-2 pt-1 text-caption transition-colors duration-150",
        pressed
          ? "border-ink font-semibold text-ink"
          : "border-transparent font-medium text-ink-3 hover:border-line hover:text-ink",
        className,
      )}
      {...rest}
    >
      <Icon className="size-6" aria-hidden="true" />
      <span className="whitespace-nowrap">{children}</span>
    </button>
  );
}
