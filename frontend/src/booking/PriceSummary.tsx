import { useEffect, useState } from "react";
import { ChevronDown } from "lucide-react";
import type { Price } from "./booking";

export function PriceBreakdown({ price }: { price: Price }) {
  const currencyFormat = new Intl.NumberFormat("en-US", { style: "currency", currency: price.currency });
  const rows: [string, number][] = [
    [`${currencyFormat.format(price.nightly_price)} × ${price.nights} night${price.nights === 1 ? "" : "s"}`, price.subtotal],
    ["Cleaning fee", price.cleaning_fee], ["Service fee (10%)", price.service_fee],
  ];
  return <dl className="space-y-4 text-body tabular-nums">
    {rows.map(([label, amount]) => <div className="flex justify-between gap-4" key={label}><dt className="text-ink-2">{label}</dt><dd>{currencyFormat.format(amount)}</dd></div>)}
    <div className="flex justify-between gap-4 border-t border-line pt-4 font-semibold"><dt>Total ({price.currency})</dt><dd>{currencyFormat.format(price.total)}</dd></div>
  </dl>;
}

export function PriceSummary({ price, photoUrl, fallbackPhotoUrl }: { price: Price | null; photoUrl?: string; fallbackPhotoUrl?: string }) {
  const [desktop, setDesktop] = useState(false);
  const [expanded, setExpanded] = useState(false);
  useEffect(() => {
    const media = window.matchMedia?.("(min-width: 1024px)");
    if (!media) return;
    const update = () => setDesktop(media.matches);
    update(); media.addEventListener("change", update);
    return () => media.removeEventListener("change", update);
  }, []);
  return <aside className="self-start rounded-xl border border-line bg-surface p-5 shadow-md lg:sticky lg:top-28 lg:p-6" aria-label="Price summary">
    {(photoUrl || fallbackPhotoUrl) && <img
      src={photoUrl || fallbackPhotoUrl}
      alt=""
      onError={event => { if (fallbackPhotoUrl && event.currentTarget.src !== fallbackPhotoUrl) event.currentTarget.src = fallbackPhotoUrl; }}
      className="mb-5 hidden aspect-[16/9] w-full rounded-lg object-cover lg:block"
    />}
    <details open={desktop || expanded} onToggle={e => { if (!desktop) setExpanded(e.currentTarget.open); }}>
      <summary className="flex min-h-11 cursor-pointer items-center justify-between gap-3 text-h3 font-semibold lg:pointer-events-none lg:list-none" tabIndex={desktop ? -1 : 0}>
        Price details <ChevronDown className="size-5 lg:hidden" aria-hidden="true" />
      </summary>
      <div className="mt-4">{price ? <PriceBreakdown price={price} /> : <p className="text-ink-2">Choose your dates to see the price.</p>}</div>
    </details>
    <p className="mt-4 text-small text-ink-2">Estimate only. We’ll show the final price after checking availability.</p>
  </aside>;
}
