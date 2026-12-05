import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { Link, useInRouterContext } from "react-router-dom";
import { postWithDeadline } from "../booking/api";
import { isPropertyDetail, propertyDetailHref } from "../property/detailData";

type TitleLookup = (propertyId: string, signal: AbortSignal) => Promise<string | null>;

const TitleLookupContext = createContext<TitleLookup | null>(null);

export const fetchPropertyTitle: TitleLookup = async (propertyId, signal) => {
  const { data } = await postWithDeadline<unknown>("/properties/get", { property_id: propertyId }, { signal });
  return isPropertyDetail(data) && data.property_id === propertyId ? data.title : null;
};

export function PropertyTitleProvider({ children, lookup = fetchPropertyTitle }: { children: ReactNode; lookup?: TitleLookup }) {
  const cached = useMemo<TitleLookup>(() => {
    const seen = new Map<string, Promise<string | null>>();
    return (propertyId) => {
      let found = seen.get(propertyId);
      if (!found) {
        found = lookup(propertyId, new AbortController().signal).catch(() => {
          seen.delete(propertyId);
          return null;
        });
        seen.set(propertyId, found);
      }
      return found;
    };
  }, [lookup]);
  return <TitleLookupContext.Provider value={cached}>{children}</TitleLookupContext.Provider>;
}

export function usePropertyTitle(propertyId: string | null | undefined): string | null {
  const lookup = useContext(TitleLookupContext);
  const [title, setTitle] = useState<string | null>(null);
  useEffect(() => {
    setTitle(null);
    if (!propertyId || !lookup) return;
    const controller = new AbortController();
    lookup(propertyId, controller.signal).then((found) => {
      if (!controller.signal.aborted) setTitle(found);
    }).catch(() => undefined);
    return () => controller.abort();
  }, [propertyId, lookup]);
  return title;
}

export function PropertyName({ propertyId }: { propertyId: string }) {
  const title = usePropertyTitle(propertyId);
  return <>{title ?? propertyId}</>;
}

const PROPERTY_ID = /(property-[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})/;

export function NamedText({ text }: { text: string }) {
  const parts = text.split(PROPERTY_ID);
  return <>{parts.map((part, i) => (i % 2 === 1 ? <PropertyName key={i} propertyId={part} /> : part))}</>;
}

function text(value: unknown): string {
  return typeof value === "string" ? value : "";
}

export function recommendedPlaceHref(propertyId: string, requirements: Record<string, unknown> | null): string {
  const guests = Number(requirements?.guests);
  return propertyDetailHref(propertyId, {
    checkIn: text(requirements?.check_in),
    checkOut: text(requirements?.check_out),
    guests: Number.isInteger(guests) && guests > 0 ? guests : 0,
  });
}

const LINK_CLASS =
  "mt-3 inline-flex min-h-11 items-center justify-center rounded-md bg-accent px-5 text-body font-medium text-white transition-colors duration-150 hover:bg-accent-hover";

export function ApprovedNextStep({ propertyId, requirements }: { propertyId: string; requirements: Record<string, unknown> | null }) {
  const inRouter = useInRouterContext();
  const href = recommendedPlaceHref(propertyId, requirements);
  const label = text(requirements?.check_in) && text(requirements?.check_out)
    ? "View and book this place"
    : "View this place and choose dates";
  return inRouter
    ? <Link to={href} className={LINK_CLASS}>{label}</Link>
    : <a href={href} className={LINK_CLASS}>{label}</a>;
}
