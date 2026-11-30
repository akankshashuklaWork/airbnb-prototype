import {
  Bath,
  Car,
  Check,
  CookingPot,
  Dumbbell,
  Flame,
  Laptop,
  PawPrint,
  Snowflake,
  Tv,
  WashingMachine,
  Waves,
  Wifi,
  type LucideIcon,
} from "lucide-react";

/** First keyword found in the amenity name wins. Unknown amenities get a plain check mark, so new ones still render. */
const KEYWORDS: ReadonlyArray<readonly [string, LucideIcon]> = [
  ["wifi", Wifi],
  ["internet", Wifi],
  ["kitchen", CookingPot],
  ["parking", Car],
  ["garage", Car],
  ["pool", Waves],
  ["air", Snowflake],
  ["conditioning", Snowflake],
  ["heat", Flame],
  ["fireplace", Flame],
  ["tv", Tv],
  ["television", Tv],
  ["washer", WashingMachine],
  ["laundry", WashingMachine],
  ["gym", Dumbbell],
  ["pet", PawPrint],
  ["workspace", Laptop],
  ["desk", Laptop],
  ["bath", Bath],
  ["hot tub", Bath],
];

export function amenityIcon(name: string): LucideIcon {
  const lower = name.toLowerCase();
  return KEYWORDS.find(([keyword]) => lower.includes(keyword))?.[1] ?? Check;
}

/** Decorative icon for an amenity row; the amenity name next to it carries the meaning. */
export function AmenityIcon({ name, className }: { name: string; className?: string }) {
  const Icon = amenityIcon(name);
  return <Icon className={className ?? "size-6 shrink-0 text-ink-2"} aria-hidden="true" />;
}
