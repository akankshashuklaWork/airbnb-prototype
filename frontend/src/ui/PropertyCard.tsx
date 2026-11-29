import { Heart } from "lucide-react";
import { generatedPhoto } from "../lib/photo";
import { cn } from "../lib/cn";
import { Price, Rating } from "./RatingPrice";

export interface PropertyCardProps {
  id: string;
  title: string;
  city: string;
  state: string;
  category: string;
  nightlyPrice: number;
  rating: number;
  reviewCount: number;
  availabilityText?: string;
  saved: boolean;
  onToggleSave: (id: string, saved: boolean) => void;
  href?: string;
  imageUrl?: string;
  imageAlt?: string;
  savePending?: boolean;
  className?: string;
}

export function PropertyCard({ className, ...p }: PropertyCardProps) {
  const fallbackPhoto = generatedPhoto(p.id);
  return (
    <article className={cn("group relative flex flex-col gap-3", className)}>
      <div className="relative overflow-hidden rounded-lg">
        <img
          src={p.imageUrl || fallbackPhoto}
          alt={p.imageAlt || `Photo of ${p.title}`}
          loading="lazy"
          onError={(event) => {
            if (event.currentTarget.src !== fallbackPhoto) event.currentTarget.src = fallbackPhoto;
          }}
          className="aspect-[4/3] w-full object-cover transition-transform duration-300 group-hover:scale-[1.03]"
        />
        <button
          type="button"
          disabled={p.savePending}
          aria-pressed={p.saved}
          aria-busy={p.savePending || undefined}
          aria-label={p.savePending ? `Updating saved status for ${p.title}` : p.saved ? `Remove ${p.title} from saved` : `Save ${p.title}`}
          onClick={() => p.onToggleSave(p.id, !p.saved)}
          className="absolute right-3 top-3 z-10 inline-flex size-11 items-center justify-center rounded-full bg-white/90 shadow-sm transition-colors hover:bg-white"
        >
          <Heart className={cn("size-5", p.saved ? "fill-danger text-danger" : "text-ink")} aria-hidden="true" />
        </button>
      </div>
      <div className="flex flex-col gap-0.5">
        <div className="flex items-start justify-between gap-3">
          <h3 className="text-body font-semibold">
            {p.href
              ? <a href={p.href} className="after:absolute after:inset-0 after:content-[''] focus-visible:after:rounded-lg">{p.city}, {p.state}</a>
              : <span>{p.city}, {p.state}</span>}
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
