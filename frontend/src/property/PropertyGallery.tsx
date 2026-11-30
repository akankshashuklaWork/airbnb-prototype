import { ChevronLeft, ChevronRight, LayoutGrid, X } from "lucide-react";
import { createPortal } from "react-dom";
import { useEffect, useId, useRef, useState, type KeyboardEvent, type MouseEvent, type TouchEvent } from "react";
import { generatedPhoto, illustrationPhoto } from "../lib/photo";

interface GalleryImage {
  url: string;
  alt_text: string;
}

interface Props {
  propertyId: string;
  title: string;
  images: GalleryImage[];
  /** Picks a matching demo photo when the listing has none. */
  propertyType?: string;
}

/** How much of the 4 by 2 desktop grid a tile takes, so that 1 to 5 photos always fill the whole width. */
function tileSpan(index: number, count: number): string {
  if (count === 1) return "col-span-4 row-span-2";
  if (count === 2) return "col-span-2 row-span-2";
  if (index === 0) return "col-span-2 row-span-2";
  if (count === 3) return "col-span-2 row-span-1";
  if (count === 4 && index === 1) return "col-span-2 row-span-1";
  return "col-span-1 row-span-1";
}

export function PropertyGallery({ propertyId, title, images, propertyType }: Props) {
  const pictures = images.length ? images.slice(0, 20) : [
    { url: generatedPhoto(propertyId, 0, propertyType), alt_text: `Illustration of ${title}` },
  ];
  const headingId = useId();
  const dialog = useRef<HTMLDivElement>(null);
  const closeButton = useRef<HTMLButtonElement>(null);
  const returnFocus = useRef<HTMLElement | null>(null);
  const touchStart = useRef<number | null>(null);
  const [active, setActive] = useState(0);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!open) return;
    const activeElement = document.activeElement;
    returnFocus.current = activeElement instanceof HTMLElement ? activeElement : null;
    document.body.style.overflow = "hidden";
    closeButton.current?.focus();
    return () => {
      document.body.style.overflow = "";
      returnFocus.current?.focus();
    };
  }, [open]);

  const show = (index: number, event: MouseEvent<HTMLElement>) => {
    setActive(index);
    returnFocus.current = event.currentTarget;
    setOpen(true);
  };

  const move = (delta: number) => {
    setActive((index) => (index + delta + pictures.length) % pictures.length);
  };

  const onTouchStart = (event: TouchEvent<HTMLDivElement>) => {
    touchStart.current = event.touches.item(0)?.clientX ?? null;
  };

  const onTouchEnd = (event: TouchEvent<HTMLDivElement>) => {
    const end = event.changedTouches.item(0)?.clientX;
    if (touchStart.current !== null && end !== undefined && Math.abs(end - touchStart.current) > 40) {
      move(end < touchStart.current ? 1 : -1);
    }
    touchStart.current = null;
  };

  const onDialogKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === "Escape") {
      event.preventDefault();
      setOpen(false);
    } else if (event.key === "ArrowRight") {
      event.preventDefault();
      move(1);
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      move(-1);
    } else if (event.key === "Tab" && dialog.current) {
      const items = [...dialog.current.querySelectorAll<HTMLElement>(
        'button:not([disabled]), [href], input:not([disabled]), [tabindex]:not([tabindex="-1"])',
      )];
      if (!items.length) return;
      const first = items[0];
      const last = items[items.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }
  };

  const photo = (image: GalleryImage, index: number, className: string) => {
    const fallback = generatedPhoto(propertyId, index, propertyType);
    const drawing = illustrationPhoto(propertyId, index);
    return (
      <img
        src={image.url || fallback}
        alt={image.alt_text || `Photo ${index + 1} of ${title}`}
        onError={(event) => {
          if (!event.currentTarget.src.startsWith("data:")) event.currentTarget.src = drawing;
        }}
        loading={index === 0 ? "eager" : "lazy"}
        className={className}
      />
    );
  };

  return (
    <section aria-label="Property photos" className="relative">
      <div
        className="relative overflow-hidden rounded-xl lg:hidden"
        onTouchStart={onTouchStart}
        onTouchEnd={onTouchEnd}
      >
        <button
          type="button"
          aria-label={`Open photo ${active + 1} of ${pictures.length}`}
          onClick={(event) => show(active, event)}
          className="block w-full focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        >
          {photo(pictures[active], active, "aspect-[4/3] w-full object-cover")}
        </button>
        {pictures.length > 1 && (
          <>
            <button type="button" aria-label="Previous photo" onClick={() => move(-1)} className="absolute left-3 top-1/2 inline-flex size-11 -translate-y-1/2 items-center justify-center rounded-full bg-white/90 shadow">
              <ChevronLeft className="size-5" aria-hidden="true" />
            </button>
            <button type="button" aria-label="Next photo" onClick={() => move(1)} className="absolute right-3 top-1/2 inline-flex size-11 -translate-y-1/2 items-center justify-center rounded-full bg-white/90 shadow">
              <ChevronRight className="size-5" aria-hidden="true" />
            </button>
          </>
        )}
        <button
          type="button"
          onClick={(event) => show(active, event)}
          className="absolute bottom-3 right-3 inline-flex min-h-11 items-center gap-2 rounded-md border border-line bg-surface px-3 text-small font-medium shadow"
        >
          <LayoutGrid className="size-4" aria-hidden="true" />
          Show all photos
        </button>
        {pictures.length > 1 && (
          <span aria-live="polite" className="absolute bottom-3 left-3 rounded-md bg-black/70 px-3 py-2 text-small text-white">
            {active + 1} / {pictures.length}
          </span>
        )}
      </div>

      <div className="relative hidden aspect-[2/1] grid-cols-4 grid-rows-2 gap-2 overflow-hidden rounded-xl lg:grid">
        {pictures.slice(0, 5).map((image, index) => (
          <button
            type="button"
            key={`${image.url}-${index}`}
            aria-label={`Open photo ${index + 1} of ${pictures.length}`}
            onClick={(event) => show(index, event)}
            className={`${tileSpan(index, Math.min(pictures.length, 5))} overflow-hidden focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent`}
          >
            {photo(image, index, "h-full w-full object-cover transition-transform duration-300 hover:scale-[1.03]")}
          </button>
        ))}
        <button
          type="button"
          onClick={(event) => show(0, event)}
          className="absolute bottom-4 right-4 inline-flex min-h-11 items-center gap-2 rounded-md border border-line bg-surface px-4 text-small font-medium shadow"
        >
          <LayoutGrid className="size-4" aria-hidden="true" />
          Show all photos
        </button>
      </div>

      {open && createPortal(
        <div
          className="fixed inset-0 z-[70] flex items-center justify-center bg-black/95 p-4 text-white"
          onClick={(event) => {
            if (event.target === event.currentTarget) setOpen(false);
          }}
        >
          <div
            ref={dialog}
            role="dialog"
            aria-modal="true"
            aria-labelledby={headingId}
            onKeyDown={onDialogKeyDown}
            className="relative flex h-full w-full max-w-6xl flex-col items-center justify-center gap-4"
          >
            <h2 id={headingId} className="sr-only">Photos of {title}</h2>
            <button
              ref={closeButton}
              type="button"
              aria-label="Close photos"
              onClick={() => setOpen(false)}
              className="absolute right-0 top-0 inline-flex size-12 items-center justify-center rounded-full hover:bg-white/15 focus-visible:outline focus-visible:outline-2 focus-visible:outline-white"
            >
              <X className="size-6" aria-hidden="true" />
            </button>
            <img
              src={pictures[active].url || generatedPhoto(propertyId, active, propertyType)}
              alt={pictures[active].alt_text || `Photo ${active + 1} of ${title}`}
              onError={(event) => {
                if (!event.currentTarget.src.startsWith("data:")) event.currentTarget.src = illustrationPhoto(propertyId, active);
              }}
              className="max-h-[78dvh] max-w-full rounded-lg object-contain"
            />
            <div className="flex items-center gap-4">
              <button type="button" aria-label="Previous photo" disabled={pictures.length < 2} onClick={() => move(-1)} className="inline-flex size-11 items-center justify-center rounded-full hover:bg-white/15 disabled:opacity-40">
                <ChevronLeft className="size-6" aria-hidden="true" />
              </button>
              <p role="status" aria-live="polite" className="min-w-20 text-center text-small">
                {active + 1} of {pictures.length}
              </p>
              <button type="button" aria-label="Next photo" disabled={pictures.length < 2} onClick={() => move(1)} className="inline-flex size-11 items-center justify-center rounded-full hover:bg-white/15 disabled:opacity-40">
                <ChevronRight className="size-6" aria-hidden="true" />
              </button>
            </div>
          </div>
        </div>,
        document.body,
      )}
    </section>
  );
}
