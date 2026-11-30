import { ChevronLeft, ChevronRight, Heart } from "lucide-react";
import { useState } from "react";
import { generatedPhoto, illustrationPhoto } from "../lib/photo";
import { cn } from "../lib/cn";
import { Price, Rating } from "./RatingPrice";

export interface CardImage {
  url: string;
  alt_text?: string;
}

export interface PropertyCardProps {
  id: string;
  title: string;
  city: string;
  state: string;
  category: string;
  /** The listing's property type (e.g. "CABIN"); picks a matching demo photo when the stay has none of its own. */
  propertyType?: string;
  nightlyPrice: number;
  rating: number;
  reviewCount: number;
  availabilityText?: string;
  saved: boolean;
  onToggleSave: (id: string, saved: boolean) => void;
  href?: string;
  imageUrl?: string;
  imageAlt?: string;
  /** Optional extra photos. With two or more, the card shows previous/next buttons and position dots. */
  images?: CardImage[];
  savePending?: boolean;
  className?: string;
}

// Previous/next buttons stay visible on touch devices (no hover there) and fade in on hover or keyboard focus elsewhere.
const ARROW_VISIBILITY =
  "opacity-100 [@media(hover:hover)]:opacity-0 [@media(hover:hover)]:group-hover:opacity-100 group-focus-within:!opacity-100 motion-reduce:transition-none";

export function PropertyCard({ className, ...p }: PropertyCardProps) {
  const fallbackPhoto = generatedPhoto(p.id, 0, p.propertyType);
  const drawing = illustrationPhoto(p.id);
  const photos: CardImage[] = p.images && p.images.length > 1 ? p.images : [];
  const [index, setIndex] = useState(0);
  const current = photos.length ? photos[Math.min(index, photos.length - 1)] : undefined;
  const src = current?.url || p.imageUrl || fallbackPhoto;
  const alt = current?.alt_text || p.imageAlt || `Photo of ${p.title}`;
  const step = (delta: number) => setIndex((i) => (i + delta + photos.length) % photos.length);

  return (
    <article className={cn("group relative flex flex-col gap-3", className)}>
      <div className="relative overflow-hidden rounded-xl bg-surface-muted">
        <img
          src={src}
          alt={alt}
          loading="lazy"
          onError={(event) => {
            if (!event.currentTarget.src.startsWith("data:")) event.currentTarget.src = drawing;
          }}
          className="aspect-[4/3] w-full object-cover transition-transform duration-300 group-hover:scale-[1.03] motion-reduce:transition-none motion-reduce:group-hover:scale-100"
        />
        <button
          type="button"
          disabled={p.savePending}
          aria-pressed={p.saved}
          aria-busy={p.savePending || undefined}
          aria-label={p.savePending ? `Updating saved status for ${p.title}` : p.saved ? `Remove ${p.title} from saved` : `Save ${p.title}`}
          onClick={() => p.onToggleSave(p.id, !p.saved)}
          className={cn(
            "absolute right-3 top-3 z-10 inline-flex size-11 items-center justify-center rounded-full transition-colors duration-150",
            // the white icon sits over any photo: a 55% black circle keeps it above 3:1 even over a pure white one (35% measured 2.9 to 3.1 on real photos)
            p.saved ? "bg-white shadow-sm hover:bg-white" : "bg-black/55 hover:bg-black/70",
          )}
        >
          <Heart className={cn("size-5", p.saved ? "fill-danger text-danger" : "text-white")} aria-hidden="true" />
        </button>

        {photos.length > 1 && (
          <>
            <button
              type="button"
              aria-label={`Previous photo of ${p.title}`}
              onClick={() => step(-1)}
              className={cn("absolute left-1 top-1/2 z-10 inline-flex size-11 -translate-y-1/2 items-center justify-center transition-opacity duration-150", ARROW_VISIBILITY)}
            >
              <span className="inline-flex size-8 items-center justify-center rounded-full bg-white/90 text-ink shadow-md">
                <ChevronLeft className="size-4" aria-hidden="true" />
              </span>
            </button>
            <button
              type="button"
              aria-label={`Next photo of ${p.title}`}
              onClick={() => step(1)}
              className={cn("absolute right-1 top-1/2 z-10 inline-flex size-11 -translate-y-1/2 items-center justify-center transition-opacity duration-150", ARROW_VISIBILITY)}
            >
              <span className="inline-flex size-8 items-center justify-center rounded-full bg-white/90 text-ink shadow-md">
                <ChevronRight className="size-4" aria-hidden="true" />
              </span>
            </button>
            <div aria-hidden="true" className="pointer-events-none absolute inset-x-0 bottom-3 flex justify-center gap-1.5">
              {photos.slice(0, 5).map((_, dot) => (
                <span key={dot} className={cn("size-1.5 rounded-full", dot === index % 5 ? "bg-white" : "bg-white/60")} />
              ))}
            </div>
            <span role="status" aria-live="polite" className="sr-only">
              Photo {index + 1} of {photos.length}
            </span>
          </>
        )}
      </div>
      <div className="flex flex-col gap-0.5">
        <div className="flex items-start justify-between gap-3">
          <h3 className="text-body font-semibold">
            {p.href
              ? <a href={p.href} className="after:absolute after:inset-0 after:content-[''] focus-visible:after:rounded-xl">{p.city}, {p.state}</a>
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
