import { Minus, Plus, X } from "lucide-react";
import { createPortal } from "react-dom";
import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { useLive } from "../auth/useLive";
import { ApiError, post } from "../lib/api";
import { postWithDeadline } from "../booking/api";
import { estimatePrice, formatDate, nightsBetween, today, validateTrip, type BookingRequest, type Price } from "../booking/booking";
import { PriceBreakdown } from "../booking/PriceSummary";
import { Button, DateRangePicker, ErrorState } from "../ui";
import type { PropertyDetail } from "./detailData";

interface StaySelection {
  checkIn: string;
  checkOut: string;
  guests: number;
}

interface Availability {
  availability_version: number;
  is_available: boolean;
  conflicting_nights: string[];
}

interface AvailabilityState {
  loading: boolean;
  data?: Availability;
  error?: ApiError;
}

interface Props {
  property: PropertyDetail;
  selection: StaySelection;
  selectionError: string | null;
  onChange: (selection: StaySelection) => void;
}

function isAvailability(value: unknown): value is Availability {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return false;
  const data = value as Record<string, unknown>;
  return Number.isInteger(data.availability_version) &&
    typeof data.is_available === "boolean" &&
    Array.isArray(data.conflicting_nights) &&
    data.conflicting_nights.every((date) => typeof date === "string");
}

function apiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error;
  if (error instanceof Error) return new ApiError(0, "REQUEST_FAILED", error.message);
  return new ApiError(0, "REQUEST_FAILED", "Could not check these dates. Please try again.");
}

function BookingFields({
  property,
  selection,
  selectionError,
  validationError,
  availability,
  price,
  onChange,
  onRetry,
  onBook,
  onJoinWaitlist,
  waitlistState,
  waitlistError,
  pinned = false,
}: {
  property: PropertyDetail;
  selection: StaySelection;
  selectionError: string | null;
  validationError: string | null;
  availability: AvailabilityState;
  price: Price | null;
  onChange: Props["onChange"];
  onRetry: () => void;
  onBook: () => void;
  onJoinWaitlist?: () => void;
  waitlistState: "idle" | "joining" | "joined";
  waitlistError: string | null;
  /** The sticky desktop card: dates and guests scroll inside it, so the status, price breakdown and request button never leave the window. */
  pinned?: boolean;
}) {
  const maxGuests = Math.min(property.capacity, 16);
  const datesValid = Boolean(selection.checkIn && selection.checkOut && !selectionError && !validationError);
  const bookingReady = datesValid && availability.data?.is_available === true && !availability.loading && !availability.error;

  return (
    <div className={pinned ? "flex max-h-[calc(100vh-11rem)] flex-col gap-5" : "space-y-5"}>
      <div>
        <p className="text-h2 font-semibold">${property.nightly_price} <span className="text-body font-normal text-ink-2">night</span></p>
        <p className="mt-1 text-small text-ink-2">{property.capacity} maximum guests</p>
      </div>
      <div className={pinned ? "min-h-0 flex-1 space-y-5 overflow-y-auto" : "space-y-5"}>
      <section aria-labelledby="detail-booking-dates" className="space-y-3">
        <h3 id="detail-booking-dates" className="text-body font-semibold">Dates</h3>
        <DateRangePicker
          start={selection.checkIn}
          end={selection.checkOut}
          min={today()}
          maxNights={30}
          onChange={(checkIn, checkOut) => onChange({ ...selection, checkIn, checkOut })}
        />
      </section>
      <section aria-labelledby="detail-booking-guests" className="space-y-2">
        <h3 id="detail-booking-guests" className="text-body font-semibold">Guests</h3>
        <div className="flex items-center justify-between rounded-md border border-line-input px-3 py-2">
          <span className="text-small">Guests</span>
          <div className="flex items-center gap-3">
            <button type="button" aria-label="Fewer guests" disabled={selection.guests <= 1} onClick={() => onChange({ ...selection, guests: Math.max(1, selection.guests - 1) })} className="inline-flex size-11 items-center justify-center rounded-full border border-line-input disabled:opacity-40">
              <Minus className="size-4" aria-hidden="true" />
            </button>
            <output aria-label="Guest count" aria-live="polite" className="min-w-16 text-center text-small">
              {selection.guests} {selection.guests === 1 ? "guest" : "guests"}
            </output>
            <button type="button" aria-label="More guests" disabled={selection.guests >= maxGuests} onClick={() => onChange({ ...selection, guests: Math.min(maxGuests, selection.guests + 1) })} className="inline-flex size-11 items-center justify-center rounded-full border border-line-input disabled:opacity-40">
              <Plus className="size-4" aria-hidden="true" />
            </button>
          </div>
        </div>
      </section>
      </div>

      <div className="space-y-5">
      {selectionError && <p role="alert" className="text-small text-danger">{selectionError}</p>}
      {validationError && <p role="alert" className="text-small text-danger">{validationError}</p>}
      {availability.loading && datesValid && <p role="status" aria-live="polite" className="text-small text-ink-2">Checking availability...</p>}
      {availability.error && <ErrorState title="Availability could not be checked" message={availability.error.message} traceId={availability.error.traceId} onRetry={onRetry} className="px-4 py-6" />}
      {availability.data?.is_available === false && (
        <>
          <p role="alert" className="rounded-md border border-danger bg-danger-bg/40 p-3 text-small text-danger">
            These dates are unavailable. Choose a different date range.
          </p>
          {onJoinWaitlist && (
            <div>
              <Button type="button" className="w-full" disabled={waitlistState === "joining" || waitlistState === "joined"} onClick={onJoinWaitlist}>
                {waitlistState === "joining" ? "Joining waitlist..." : waitlistState === "joined" ? "Joined waitlist" : "Join waitlist"}
              </Button>
              {waitlistError && <p role="alert" className="mt-2 text-small text-danger">{waitlistError}</p>}
            </div>
          )}
        </>
      )}
      {availability.data?.is_available === true && !availability.loading && (
        <p role="status" aria-live="polite" className="text-small text-ink-2">These dates are available.</p>
      )}
      {waitlistState === "joined" && (
        <p role="status" className="text-small text-ink-2">You are on the waitlist. Check Trips for your offer status.</p>
      )}

      {price && (
        <div className="border-t border-line pt-4">
          <PriceBreakdown price={price} />
          <p className="mt-3 text-caption text-ink-3">Price estimate. Final availability and price are confirmed when you request to book.</p>
        </div>
      )}
      <Button type="button" size="lg" className="w-full" disabled={!bookingReady} onClick={onBook}>
        {availability.loading ? "Checking dates..." : "Request to book"}
      </Button>
      {!selection.checkIn || !selection.checkOut ? (
        <p className="text-center text-small text-ink-2">Choose your dates to check availability.</p>
      ) : null}
      </div>
    </div>
  );
}

export function BookingCard({ property, selection, selectionError, onChange }: Props) {
  const { session } = useAuth();
  const navigate = useNavigate();
  const [availability, setAvailability] = useState<AvailabilityState>({ loading: false });
  const [retry, setRetry] = useState(0);
  const [waitlistState, setWaitlistState] = useState<"idle" | "joining" | "joined">("idle");
  const [waitlistError, setWaitlistError] = useState<string | null>(null);
  const [sheetOpen, setSheetOpen] = useState(false);
  const dialogId = useId();
  const sheet = useRef<HTMLDivElement>(null);
  const closeButton = useRef<HTMLButtonElement>(null);
  const openButton = useRef<HTMLButtonElement>(null);

  const joinWaitlist = async () => {
    if (!session || session.user.role !== "guest") {
      setWaitlistError("Sign in with a guest account to join this waitlist.");
      return;
    }
    if (!selection.checkIn || !selection.checkOut) {
      setWaitlistError("Choose check-in and check-out dates before joining.");
      return;
    }
    setWaitlistState("joining");
    setWaitlistError(null);
    try {
      await post("/waitlist/join", {
        property_id: property.property_id,
        check_in: selection.checkIn,
        check_out: selection.checkOut,
        guest_count: selection.guests,
      });
      setWaitlistState("joined");
    } catch (error) {
      setWaitlistState("idle");
      setWaitlistError(error instanceof ApiError ? error.message : "Could not join this waitlist.");
    }
  };

  const updateSelection = (next: typeof selection) => {
    setWaitlistState("idle");
    setWaitlistError(null);
    onChange(next);
  };
  const trip: BookingRequest = {
    property_id: property.property_id,
    check_in: selection.checkIn,
    check_out: selection.checkOut,
    guest_count: selection.guests,
  };
  const validationError = selection.checkIn || selection.checkOut
    ? validateTrip(trip, property.capacity)
    : null;
  const validDates = !!selection.checkIn && !!selection.checkOut && !validationError && !selectionError;
  const nights = validDates ? nightsBetween(selection.checkIn, selection.checkOut) : 0;
  const price = validDates && nights > 0 && nights <= 30
    ? estimatePrice(nights, property.nightly_price, property.cleaning_fee)
    : null;

  useEffect(() => {
    if (!validDates) {
      setAvailability({ loading: false });
      return;
    }
    let active = true;
    const controller = new AbortController();
    setAvailability({ loading: true });
    postWithDeadline<unknown>("/properties/availability", {
      action: "QUERY",
      property_id: property.property_id,
      start_date: selection.checkIn,
      end_date: selection.checkOut,
    }, { signal: controller.signal }).then(({ data }) => {
      if (!isAvailability(data)) throw new ApiError(502, "INVALID_RESPONSE", "The availability service returned an invalid response.");
      if (active) setAvailability({ loading: false, data });
    }).catch((error: unknown) => {
      if (active && !controller.signal.aborted) setAvailability({ loading: false, error: apiError(error) });
    });
    return () => {
      active = false;
      controller.abort();
    };
  }, [property.property_id, selection.checkIn, selection.checkOut, validDates, retry]);

  useLive([`property:${property.property_id}`], (frame) => {
    if (frame?.type !== "availability.changed" ||
        frame.channel !== `property:${property.property_id}` ||
        typeof frame.data?.start_date !== "string" ||
        typeof frame.data?.end_date !== "string") return;
    if (!selection.checkIn || !selection.checkOut) return;
    if (frame.data.start_date < selection.checkOut && frame.data.end_date > selection.checkIn) {
      setRetry((value) => value + 1);
    }
  });

  useEffect(() => {
    if (!sheetOpen) return;
    const previous = document.activeElement;
    document.body.style.overflow = "hidden";
    closeButton.current?.focus();
    return () => {
      document.body.style.overflow = "";
      if (previous instanceof HTMLElement) previous.focus();
    };
  }, [sheetOpen]);

  const onSheetKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === "Escape") {
      event.preventDefault();
      setSheetOpen(false);
      return;
    }
    if (event.key !== "Tab" || !sheet.current) return;
    const items = [...sheet.current.querySelectorAll<HTMLElement>(
      'button:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])',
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
  };

  const book = () => {
    const query = new URLSearchParams({
      check_in: selection.checkIn,
      check_out: selection.checkOut,
      guests: String(selection.guests),
    });
    setSheetOpen(false);
    navigate(`/book/${encodeURIComponent(property.property_id)}?${query}`);
  };

  const mobileBottom = session?.user.role === "guest"
    ? "bottom-[calc(4rem+env(safe-area-inset-bottom))]"
    : "bottom-0";

  return (
    <>
      <aside aria-label="Booking" className="hidden self-start rounded-xl border border-line bg-surface p-5 shadow-sm lg:sticky lg:top-28 lg:block lg:p-6">
        <BookingFields
          property={property}
          selection={selection}
          selectionError={selectionError}
          validationError={validationError}
          availability={availability}
          price={price}
          onChange={updateSelection}
          onRetry={() => setRetry((value) => value + 1)}
          onBook={book}
          onJoinWaitlist={session?.user.role === "guest" ? joinWaitlist : undefined}
          waitlistState={waitlistState}
          waitlistError={waitlistError}
          pinned
        />
      </aside>

      <div className={`fixed inset-x-0 ${mobileBottom} z-30 border-t border-line bg-surface p-3 pb-[env(safe-area-inset-bottom)] shadow-lg lg:hidden`}>
        <div className="mx-auto flex max-w-xl items-center justify-between gap-4">
          <div>
            <p className="font-semibold">${property.nightly_price} <span className="font-normal text-ink-2">night</span></p>
            <p className="text-caption text-ink-2">
              {selection.checkIn && selection.checkOut ? `${formatDate(selection.checkIn)} to ${formatDate(selection.checkOut)}` : "Choose dates"}
            </p>
          </div>
          <Button ref={openButton} type="button" size="lg" onClick={() => setSheetOpen(true)}>
            {selection.checkIn && selection.checkOut ? "Check availability" : "Choose dates"}
          </Button>
        </div>
      </div>

      {sheetOpen && createPortal(
        <div
          className="fixed inset-0 z-[60] flex items-end justify-center bg-black/40 sm:items-center"
          onClick={(event) => {
            if (event.target === event.currentTarget) setSheetOpen(false);
          }}
        >
          <div
            ref={sheet}
            role="dialog"
            aria-modal="true"
            aria-labelledby={dialogId}
            onKeyDown={onSheetKeyDown}
            className="max-h-[92dvh] w-full overflow-y-auto rounded-t-2xl bg-surface p-5 shadow-xl sm:max-w-lg sm:rounded-xl"
          >
            <div className="mb-5 flex items-center justify-between">
              <h2 id={dialogId} className="text-h2 font-semibold">Booking details</h2>
              <button ref={closeButton} type="button" aria-label="Close booking details" onClick={() => setSheetOpen(false)} className="inline-flex size-11 items-center justify-center rounded-full hover:bg-surface-muted">
                <X className="size-5" aria-hidden="true" />
              </button>
            </div>
            <BookingFields
              property={property}
              selection={selection}
              selectionError={selectionError}
              validationError={validationError}
              availability={availability}
              price={price}
              onChange={updateSelection}
              onRetry={() => setRetry((value) => value + 1)}
              onBook={book}
              onJoinWaitlist={session?.user.role === "guest" ? joinWaitlist : undefined}
              waitlistState={waitlistState}
              waitlistError={waitlistError}
            />
          </div>
        </div>,
        document.body,
      )}
    </>
  );
}
