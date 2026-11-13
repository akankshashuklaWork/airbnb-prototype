import { Heart } from "lucide-react";
import { generatedPhoto } from "../lib/photo";
import { cn } from "../lib/cn";
import { Price, Rating } from "./RatingPrice";

export interface PropertyCardProps {
  id: string;
  title: string;
  city: string;
  state: string;
  /** Short category / description line, e.g. "Apartment - 2 guests". */
  category: string;
  nightlyPrice: number;
  rating: number;
  reviewCount: number;
  /** Optional, e.g. "Available Dec 2-4" when dates were searched. */
  availabilityText?: string;
  saved: boolean;
  onToggleSave: (id: string, saved: boolean) => void;
  href: string;
  className?: string;
}

/**
 * Marketplace-style card: large rounded image, save heart, location + rating, category, price.
 * The whole card is one link (the title); the heart sits above it and stays a separate button.
 */
export function PropertyCard({ className, ...p }: PropertyCardProps) {
  return (
    <article className={cn("group relative flex flex-col gap-3", className)}>
      <div className="relative overflow-hidden rounded-lg">
        <img
          src={generatedPhoto(p.id)}
          alt={`Photo of ${p.title}`}
          loading="lazy"
          className="aspect-[4/3] w-full object-cover transition-transform duration-300 group-hover:scale-[1.03]"
        />
        <button
          type="button"
          aria-pressed={p.saved}
          aria-label={p.saved ? `Remove ${p.title} from saved` : `Save ${p.title}`}
          onClick={() => p.onToggleSave(p.id, !p.saved)}
          className="absolute right-3 top-3 z-10 inline-flex size-11 items-center justify-center rounded-full bg-white/90 shadow-sm transition-colors hover:bg-white"
        >
          <Heart className={cn("size-5", p.saved ? "fill-danger text-danger" : "text-ink")} aria-hidden="true" />
        </button>
      </div>
      <div className="flex flex-col gap-0.5">
        <div className="flex items-start justify-between gap-3">
          <h3 className="text-body font-semibold">
            <a href={p.href} className="after:absolute after:inset-0 after:content-[''] focus-visible:after:rounded-lg">
              {p.city}, {p.state}
            </a>
          </h3>
          <Rating value={p.rating} count={p.reviewCount} className="shrink-0" />
        </div>
        <p className="text-small text-ink-2">{p.title}</p>
        <p className="text-small text-ink-3">{p.category}</p>
        {p.availabilityText && <p className="text-small text-ink-3">{p.availabilityText}</p>}
        <Price amount={p.nightlyPrice} className="mt-1" />
      </div>
    </article>
  );
}
