import { Heart, MapPin, Share2, ShieldCheck } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { ViewerCount } from "../presence/ViewerCount";
import { postWithDeadline } from "../booking/api";
import { today, validateTrip, type BookingRequest } from "../booking/booking";
import { ApiError, post } from "../lib/api";
import { generatedPhoto } from "../lib/photo";
import { recordView } from "../lib/views";
import { AmenityIcon, Button, EmptyState, ErrorState, Rating, Skeleton } from "../ui";
import { useToast } from "../ui/Toast";
import { BookingCard } from "../property/BookingCard";
import { PropertyGallery } from "../property/PropertyGallery";
import { PropertyReviews } from "../reviews/PropertyReviewsPage";
import {
  invalidDetailResponse,
  isHostDetail,
  isPropertyDetail,
  type HostDetail,
  type PropertyDetail,
} from "../property/detailData";

interface StaySelection {
  checkIn: string;
  checkOut: string;
  guests: number;
}

function isCalendarDate(value: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const date = new Date(`${value}T00:00:00Z`);
  return Number.isFinite(date.getTime()) && date.toISOString().slice(0, 10) === value;
}

function readSelection(query: string): { selection: StaySelection; error: string | null } {
  const params = new URLSearchParams(query);
  const rawCheckIn = params.get("check_in") ?? "";
  const rawCheckOut = params.get("check_out") ?? "";
  const rawGuests = params.get("guests");
  let checkIn = rawCheckIn;
  let checkOut = rawCheckOut;
  let guests = 1;
  let error: string | null = null;

  if ((rawCheckIn && (!isCalendarDate(rawCheckIn) || rawCheckIn < today())) ||
      (rawCheckOut && (!isCalendarDate(rawCheckOut) || rawCheckOut < today())) ||
      (rawCheckOut && !rawCheckIn)) {
    checkIn = "";
    checkOut = "";
    error = "Dates in this link are invalid or have passed. Choose your dates again.";
  } else if (checkIn && checkOut) {
    const request: BookingRequest = { property_id: "property", check_in: checkIn, check_out: checkOut, guest_count: 1 };
    error = validateTrip(request, 16);
  }

  if (rawGuests !== null) {
    const parsedGuests = /^\d+$/.test(rawGuests) ? Number(rawGuests) : 0;
    if (!Number.isInteger(parsedGuests) || parsedGuests < 1 || parsedGuests > 16) {
      error ??= "Choose a whole number of guests from 1 to 16.";
    } else {
      guests = parsedGuests;
    }
  }

  return { selection: { checkIn, checkOut, guests }, error };
}

function titleCase(value: string): string {
  return value.toLowerCase().replace(/(^|[_\s])\w/g, (letter) => letter.toUpperCase()).replaceAll("_", " ");
}

function hostSince(value: string): string | null {
  const date = new Date(`${value}T00:00:00Z`);
  if (!Number.isFinite(date.getTime())) return null;
  return new Intl.DateTimeFormat("en-US", { month: "long", year: "numeric", timeZone: "UTC" }).format(date);
}

function DetailSkeleton() {
  return (
    <section role="status" aria-label="Loading property details" className="space-y-6">
      <Skeleton className="h-10 w-2/3" />
      <Skeleton className="aspect-[4/3] w-full rounded-xl lg:aspect-[2/1]" />
      <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="space-y-4">
          <Skeleton className="h-8 w-1/2" />
          <Skeleton className="h-24 w-full" />
          <Skeleton className="h-24 w-full" />
        </div>
        <Skeleton className="h-96 w-full rounded-xl" />
      </div>
      <span className="sr-only">Loading property details</span>
    </section>
  );
}

function toApiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error;
  if (error instanceof Error) return new ApiError(0, "REQUEST_FAILED", error.message);
  return new ApiError(0, "REQUEST_FAILED", "The property details could not be loaded. Please try again.");
}

export function PropertyDetailPage() {
  const { propertyId = "" } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const paramsKey = searchParams.toString();
  const parsedSelection = useMemo(() => readSelection(paramsKey), [paramsKey]);
  const [selection, setSelection] = useState(parsedSelection.selection);
  const [selectionError, setSelectionError] = useState(parsedSelection.error);
  const [property, setProperty] = useState<PropertyDetail | null>(null);
  const [propertyError, setPropertyError] = useState<ApiError | null>(null);
  const [propertyRetry, setPropertyRetry] = useState(0);
  const [host, setHost] = useState<HostDetail | null>(null);
  const [hostError, setHostError] = useState<ApiError | null>(null);
  const [hostLoading, setHostLoading] = useState(false);
  const [hostRetry, setHostRetry] = useState(0);
  const [saved, setSaved] = useState(false);
  const [saving, setSaving] = useState(false);
  const { session } = useAuth();
  const { show } = useToast();

  useEffect(() => {
    setSelection(parsedSelection.selection);
    setSelectionError(parsedSelection.error);
  }, [parsedSelection]);

  useEffect(() => {
    if (!propertyId) return;
    let active = true;
    const controller = new AbortController();
    setProperty(null);
    setPropertyError(null);
    postWithDeadline<unknown>("/properties/get", { property_id: propertyId }, { signal: controller.signal }).then(({ data }) => {
      if (!isPropertyDetail(data) || data.property_id !== propertyId) {
        throw invalidDetailResponse("The property service returned incomplete property details.");
      }
      if (active) setProperty(data);
    }).catch((error: unknown) => {
      if (active && !controller.signal.aborted) setPropertyError(toApiError(error));
    });
    return () => {
      active = false;
      controller.abort();
    };
  }, [propertyId, propertyRetry]);

  const viewerId = session?.user.id;
  useEffect(() => {
    if (property) recordView(property, "detail", viewerId);
  }, [property, viewerId]);

  useEffect(() => {
    if (!property || !session) {
      setHost(null);
      setHostError(null);
      setHostLoading(false);
      return;
    }
    let active = true;
    const controller = new AbortController();
    setHost(null);
    setHostError(null);
    setHostLoading(true);
    postWithDeadline<unknown>("/hosts/get", { host_id: property.host_id }, { signal: controller.signal }).then(({ data }) => {
      if (!isHostDetail(data)) throw invalidDetailResponse("The host service returned an invalid host profile.");
      if (active) setHost(data);
    }).catch((error: unknown) => {
      if (active && !controller.signal.aborted) setHostError(toApiError(error));
    }).finally(() => {
      if (active) setHostLoading(false);
    });
    return () => {
      active = false;
      controller.abort();
    };
  }, [property?.host_id, property, session?.token, hostRetry]);

  // The listing does not say whether this guest saved it, so look in the guest's saved list (50 a page, at most 20 pages).
  // If the lookup fails the heart simply stays "Save": pressing it still works.
  const role = session?.user.role;
  const propertyKey = property?.property_id;
  useEffect(() => {
    setSaved(false);
    if (!propertyKey || role !== "guest") return;
    let active = true;
    const controller = new AbortController();
    (async () => {
      for (let page = 1; page <= 20; page += 1) {
        const result = await post<{ property_id: string }[]>("/properties/saved", { page, page_size: 50 }, { signal: controller.signal });
        if (!active) return;
        if (result.data.some((row) => row.property_id === propertyKey)) {
          setSaved(true);
          return;
        }
        if (page * 50 >= (result.page?.total ?? 0)) return;
      }
    })().catch(() => undefined);
    return () => {
      active = false;
      controller.abort();
    };
  }, [propertyKey, role, session?.token]);

  const updateSelection = (next: StaySelection) => {
    setSelection(next);
    setSelectionError(null);
    const query = new URLSearchParams(paramsKey);
    if (next.checkIn) query.set("check_in", next.checkIn);
    else query.delete("check_in");
    if (next.checkOut) query.set("check_out", next.checkOut);
    else query.delete("check_out");
    query.set("guests", String(next.guests));
    setSearchParams(query, { replace: true });
  };

  const save = async () => {
    if (session?.user.role !== "guest") {
      show({
        title: session ? "Guest account required" : "Log in to save stays",
        description: session ? "Only guest accounts can save properties." : "Sign in with a guest account to keep this stay in your saved list.",
        tone: "info",
      });
      return;
    }
    if (!property) return;
    setSaving(true);
    try {
      const { data } = await post<{ saved: boolean }>("/properties/save", {
        property_id: property.property_id,
        action: saved ? "unsave" : "save",
      });
      if (typeof data?.saved !== "boolean") throw invalidDetailResponse("The saved-property service returned an invalid response.");
      setSaved(data.saved);
      show({ title: data.saved ? "Stay saved" : "Stay removed from saved", tone: "success" });
    } catch (error) {
      const failure = toApiError(error);
      show({
        title: "Could not update saved stays",
        description: failure.traceId ? `${failure.message} Reference: ${failure.traceId}` : failure.message,
        tone: "error",
      });
    } finally {
      setSaving(false);
    }
  };

  const share = async () => {
    if (!property) return;
    const url = window.location.href;
    try {
      if (navigator.share) {
        await navigator.share({ title: property.title, url });
      } else if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(url);
        show({ title: "Link copied", tone: "success" });
      } else {
        throw new Error("Sharing is not available in this browser.");
      }
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      show({
        title: "Could not share this stay",
        description: error instanceof Error ? error.message : "Try copying the page address.",
        tone: "error",
      });
    }
  };

  if (propertyError?.status === 404 || propertyError?.code === "PROPERTY_NOT_FOUND") {
    return (
      <section aria-labelledby="property-not-found">
        <h1 id="property-not-found" className="sr-only">Property not found</h1>
        <EmptyState
          title="This stay could not be found"
          description="It may have been removed or the link may be incorrect."
          action={<Link className="min-h-11 text-accent underline" to="/">Explore stays</Link>}
        />
      </section>
    );
  }
  if (propertyError) {
    return <ErrorState title="We could not load this stay" message={propertyError.message} traceId={propertyError.traceId} onRetry={() => setPropertyRetry((value) => value + 1)} />;
  }
  if (!property) return <DetailSkeleton />;
  if (property.status !== "ACTIVE") {
    return (
      <section aria-labelledby="property-unavailable">
        <h1 id="property-unavailable" className="sr-only">Stay unavailable</h1>
        <EmptyState
          title="This stay is unavailable"
          description="This listing is not accepting booking requests right now."
          action={<Link className="min-h-11 text-accent underline" to="/">Explore stays</Link>}
        />
      </section>
    );
  }

  const amenities = property.amenities.map(titleCase);
  return (
    <section aria-labelledby="property-title" className="space-y-8 pb-28 lg:pb-0">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 id="property-title" className="text-h1 font-semibold">{property.title}</h1>
          <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-2 text-small text-ink-2">
            <Rating value={property.rating} count={property.review_count} />
            <span className="inline-flex items-center gap-1"><MapPin className="size-4" aria-hidden="true" />{property.city}, {property.state}</span>
          </div>
          <ViewerCount propertyId={property.property_id} />
        </div>
        <div className="flex gap-2">
          <Button type="button" variant="secondary" disabled={saving} aria-pressed={saved} aria-label={saved ? "Remove stay from saved" : "Save stay"} onClick={save}>
            <Heart className={`size-4 ${saved ? "fill-danger text-danger" : ""}`} aria-hidden="true" />
            {saved ? "Saved" : "Save"}
          </Button>
          <Button type="button" variant="secondary" onClick={share}>
            <Share2 className="size-4" aria-hidden="true" />
            Share
          </Button>
        </div>
      </div>

      <PropertyGallery propertyId={property.property_id} title={property.title} images={property.images} propertyType={property.property_type} />

      <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_22rem] lg:gap-12">
        <div className="min-w-0 space-y-8">
          <section aria-labelledby="property-overview" className="border-b border-line pb-6">
            <h2 id="property-overview" className="text-h2 font-semibold">{titleCase(property.property_type)} stay</h2>
            <p className="mt-2 text-body text-ink-2">
              {property.bedrooms} {property.bedrooms === 1 ? "bedroom" : "bedrooms"} · {property.bathrooms} {property.bathrooms === 1 ? "bathroom" : "bathrooms"} · Up to {property.capacity} guests
            </p>
            {property.instant_book && <p className="mt-3 inline-flex items-center gap-2 text-small text-ink-2"><ShieldCheck className="size-4" aria-hidden="true" />Instant booking may be available</p>}
          </section>

          <section aria-labelledby="property-description" className="border-b border-line pb-6">
            <h2 id="property-description" className="text-h2 font-semibold">About this stay</h2>
            <p className="mt-3 whitespace-pre-line text-body leading-relaxed">{property.description}</p>
          </section>

          <section aria-labelledby="property-amenities" className="border-b border-line pb-6">
            <h2 id="property-amenities" className="text-h2 font-semibold">What this place offers</h2>
            {amenities.length ? (
              <ul className="mt-4 grid gap-3 sm:grid-cols-2" aria-label="Amenities">
                {amenities.map((amenity) => <li key={amenity} className="flex min-h-11 items-center gap-4 border-b border-line text-body"><AmenityIcon name={amenity} />{amenity}</li>)}
              </ul>
            ) : (
              <p className="mt-3 text-body text-ink-2">No amenities have been listed.</p>
            )}
          </section>

          <section aria-labelledby="property-host" className="border-b border-line pb-6">
            <h2 id="property-host" className="text-h2 font-semibold">Meet your host</h2>
            {hostLoading ? (
              <div role="status" aria-label="Loading host information" className="mt-4 flex items-center gap-4">
                <Skeleton className="size-16 rounded-full" />
                <Skeleton className="h-6 w-40" />
              </div>
            ) : hostError ? (
              <div role="alert" className="mt-3 space-y-3">
                <p className="text-small text-danger">{hostError.message}</p>
                {hostError.traceId && <p className="text-caption text-ink-3">Reference: {hostError.traceId}</p>}
                <Button type="button" variant="secondary" size="sm" onClick={() => setHostRetry((value) => value + 1)}>Retry host details</Button>
              </div>
            ) : host ? (
              <div className="mt-4 flex items-center gap-4">
                <img
                  src={host.profile_photo_url || generatedPhoto(property.host_id)}
                  alt={host.profile_photo_url ? `${host.name}'s profile` : "Host profile illustration"}
                  onError={(event) => {
                    const fallback = generatedPhoto(property.host_id);
                    if (event.currentTarget.src !== fallback) event.currentTarget.src = fallback;
                  }}
                  className="size-16 rounded-full object-cover"
                />
                <div>
                  <p className="font-semibold">{host.name}</p>
                  {hostSince(host.host_since) && <p className="mt-1 text-small text-ink-2">Hosting since {hostSince(host.host_since)}</p>}
                  {host.verification_status === "VERIFIED" && <p className="mt-1 text-small text-ink-2">Verified host</p>}
                </div>
              </div>
            ) : (
              <p className="mt-3 text-body text-ink-2">Sign in to see host profile details.</p>
            )}
          </section>

          <section aria-labelledby="property-reviews">
            <h2 id="property-reviews" className="text-h2 font-semibold">Reviews</h2>
            <PropertyReviews propertyId={property.property_id} />
          </section>
        </div>

        <BookingCard
          property={property}
          selection={selection}
          selectionError={selectionError}
          onChange={updateSelection}
        />
      </div>
    </section>
  );
}
