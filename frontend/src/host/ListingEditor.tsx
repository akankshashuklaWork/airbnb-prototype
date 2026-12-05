import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { ApiError, post } from "../lib/api";
import { Button, ErrorState, TextField, useToast } from "../ui";
import { DEMO_PHOTOS } from "../lib/photo";
import { mutate } from "./data";

export const PROPERTY_TYPES = ["APARTMENT", "HOUSE", "CONDO", "ROOM", "CABIN", "LOFT", "VILLA"] as const;
export const AMENITIES = [
  "wifi", "kitchen", "parking", "pool", "air_conditioning", "heating", "washer", "dryer",
  "workspace", "gym", "ev_charger", "tv", "hot_tub", "bbq", "balcony", "fireplace",
] as const;
export const STATUSES = ["ACTIVE", "DRAFT", "INACTIVE"] as const;

export interface ListingImage { url: string; alt_text: string }
export interface ListingDetails {
  property_id: string;
  title: string;
  description: string;
  property_type: string;
  address_line: string;
  city: string;
  state: string;
  postal_code: string | null;
  latitude: number | null;
  longitude: number | null;
  capacity: number;
  bedrooms: number;
  bathrooms: number;
  nightly_price: number;
  cleaning_fee: number;
  amenities: string[];
  instant_book: boolean;
  images: ListingImage[];
  status: string;
  row_version: number;
}

interface Draft {
  title: string;
  description: string;
  property_type: string;
  address_line: string;
  city: string;
  state: string;
  postal_code: string;
  latitude: string;
  longitude: string;
  capacity: string;
  bedrooms: string;
  bathrooms: string;
  nightly_price: string;
  cleaning_fee: string;
  amenities: string[];
  instant_book: boolean;
  images: ListingImage[];
  status: string;
}

type Errors = Partial<Record<keyof Draft, string>>;

const EMPTY: Draft = {
  title: "", description: "", property_type: "APARTMENT", address_line: "", city: "", state: "", postal_code: "",
  latitude: "", longitude: "", capacity: "2", bedrooms: "1", bathrooms: "1", nightly_price: "", cleaning_fee: "0",
  amenities: [], instant_book: false, images: [], status: "ACTIVE",
};

const label = (value: string) => value.replace(/_/g, " ").replace(/^\w/, first => first.toUpperCase());
const text = (value: number | null) => (value === null || value === undefined ? "" : String(value));

function fromListing(listing: ListingDetails): Draft {
  return {
    title: listing.title, description: listing.description, property_type: listing.property_type,
    address_line: listing.address_line, city: listing.city, state: listing.state,
    postal_code: listing.postal_code ?? "", latitude: text(listing.latitude), longitude: text(listing.longitude),
    capacity: String(listing.capacity), bedrooms: String(listing.bedrooms), bathrooms: String(listing.bathrooms),
    nightly_price: String(listing.nightly_price), cleaning_fee: String(listing.cleaning_fee),
    amenities: [...listing.amenities], instant_book: listing.instant_book,
    images: listing.images.map(image => ({ ...image })), status: listing.status,
  };
}

function number(value: string, min: number, max: number, decimals: number, halves = false) {
  const trimmed = value.trim();
  const pattern = decimals === 0 ? /^-?\d+$/ : new RegExp(`^-?\\d+(\\.\\d{1,${decimals}})?$`);
  if (!trimmed) return "Enter a number.";
  if (!pattern.test(trimmed)) return decimals === 0 ? "Enter a whole number." : `Enter a number with at most ${decimals} decimal places.`;
  const parsed = Number(trimmed);
  if (parsed < min || parsed > max) return `Enter a value from ${min} to ${max}.`;
  if (halves && (parsed * 2) % 1 !== 0) return "Use whole or half numbers, for example 1.5.";
  return undefined;
}

export function validate(draft: Draft): Errors {
  const errors: Errors = {};
  const required: [keyof Draft, number][] = [["title", 160], ["description", 5000], ["address_line", 200], ["city", 80], ["state", 40]];
  for (const [field, max] of required) {
    const value = String(draft[field]).trim();
    if (!value) errors[field] = "This field is required.";
    else if (value.length > max) errors[field] = `Use at most ${max} characters.`;
  }
  if (draft.postal_code.trim().length > 16) errors.postal_code = "Use at most 16 characters.";
  const checks: [keyof Draft, string | undefined][] = [
    ["capacity", number(draft.capacity, 1, 16, 0)],
    ["bedrooms", number(draft.bedrooms, 0, 20, 0)],
    ["bathrooms", number(draft.bathrooms, 0, 20, 1, true)],
    ["nightly_price", number(draft.nightly_price, 1, 10000, 2)],
    ["cleaning_fee", number(draft.cleaning_fee, 0, 2000, 2)],
  ];
  for (const [field, message] of checks) if (message) errors[field] = message;
  const hasLat = draft.latitude.trim() !== "", hasLng = draft.longitude.trim() !== "";
  if (hasLat !== hasLng) errors[hasLat ? "longitude" : "latitude"] = "Enter both latitude and longitude, or neither.";
  if (hasLat) { const message = number(draft.latitude, -90, 90, 6); if (message) errors.latitude = message; }
  if (hasLng) { const message = number(draft.longitude, -180, 180, 6); if (message) errors.longitude = message; }
  if (draft.images.some(image => !image.url.trim() || !image.alt_text.trim())) errors.images = "Every photo needs a link and a description.";
  if (draft.images.length > 20) errors.images = "Add at most 20 photos.";
  return errors;
}

function payload(draft: Draft) {
  return {
    title: draft.title.trim(), description: draft.description.trim(), property_type: draft.property_type,
    address_line: draft.address_line.trim(), city: draft.city.trim(), state: draft.state.trim(),
    postal_code: draft.postal_code.trim() || null,
    latitude: draft.latitude.trim() === "" ? null : Number(draft.latitude),
    longitude: draft.longitude.trim() === "" ? null : Number(draft.longitude),
    capacity: Number(draft.capacity), bedrooms: Number(draft.bedrooms), bathrooms: Number(draft.bathrooms),
    nightly_price: Number(draft.nightly_price), cleaning_fee: Number(draft.cleaning_fee),
    amenities: AMENITIES.filter(amenity => draft.amenities.includes(amenity)), instant_book: draft.instant_book,
    images: draft.images.map(image => ({ url: image.url.trim(), alt_text: image.alt_text.trim() })), status: draft.status,
  };
}

function changes(before: ReturnType<typeof payload>, after: ReturnType<typeof payload>) {
  const out: Record<string, unknown> = {};
  for (const key of Object.keys(after) as (keyof typeof after)[]) {
    if (JSON.stringify(before[key]) !== JSON.stringify(after[key])) out[key] = after[key];
  }
  return out;
}

function createBody(draft: Draft) {
  const body: Record<string, unknown> = payload(draft);
  for (const key of ["postal_code", "latitude", "longitude"]) if (body[key] === null) delete body[key];
  return body;
}

interface EditorProps {
  propertyId?: string;
  onSaved: (listing: ListingDetails) => void;
  onCancel: () => void;
  onDeleted?: (propertyId: string) => void;
}

export function ListingEditor({ propertyId, onSaved, onCancel, onDeleted }: EditorProps) {
  const toast = useToast();
  const [loaded, setLoaded] = useState<ListingDetails | null>(null);
  const [loadError, setLoadError] = useState<ApiError | null>(null);
  const [reloadCount, setReloadCount] = useState(0);
  const [draft, setDraft] = useState<Draft>(EMPTY);
  const [errors, setErrors] = useState<Errors>({});
  const [serverError, setServerError] = useState<ApiError | null>(null);
  const [saving, setSaving] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [picking, setPicking] = useState(false);
  const [mapOpen, setMapOpen] = useState(false);
  const deleteButton = useRef<HTMLButtonElement>(null);
  const wasConfirmingDelete = useRef(false);
  useEffect(() => {
    if (wasConfirmingDelete.current && !confirmDelete) deleteButton.current?.focus();
    wasConfirmingDelete.current = confirmDelete;
  }, [confirmDelete]);
  const [deleting, setDeleting] = useState(false);
  const formId = useId();

  useEffect(() => {
    if (!propertyId) return;
    let active = true;
    setLoadError(null);
    post<ListingDetails>("/properties/get", { property_id: propertyId }).then(
      result => { if (active) { setLoaded(result.data); setDraft(fromListing(result.data)); setMapOpen(result.data.latitude !== null); setServerError(null); } },
      error => { if (active) setLoadError(error instanceof ApiError ? error : new ApiError(0, "UNKNOWN", "Could not load this listing.")); },
    );
    return () => { active = false; };
  }, [propertyId, reloadCount]);

  const set = <K extends keyof Draft>(key: K, value: Draft[K]) => {
    setDraft(previous => ({ ...previous, [key]: value }));
    setErrors(previous => ({ ...previous, [key]: undefined }));
  };

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (saving) return;
    const found = validate(draft);
    setErrors(found);
    if (Object.values(found).some(Boolean)) {
      const photo = draft.images.findIndex(image => !image.url.trim() || !image.alt_text.trim());
      const targets = Object.keys(found).map(key => {
        const name = key === "images" && photo >= 0
          ? `photo-${photo}-${!draft.images[photo].url.trim() ? "url" : "description"}` : key;
        return `[name="${name}"]`;
      });
      if (found.latitude || found.longitude) {
        setMapOpen(true);
        const details = event.currentTarget.querySelector("details");
        if (details) details.open = true;
      }
      event.currentTarget.querySelector<HTMLElement>(targets.join(","))?.focus();
      return;
    }
    setSaving(true);
    setServerError(null);
    try {
      let saved: ListingDetails;
      if (loaded) {
        const diff = changes(payload(fromListing(loaded)), payload(draft));
        if (Object.keys(diff).length === 0) { onSaved(loaded); return; }
        saved = (await mutate<ListingDetails>("/properties/update", {
          property_id: loaded.property_id, expected_row_version: loaded.row_version, ...diff,
        })).data;
      } else {
        saved = (await mutate<ListingDetails>("/properties/create", createBody(draft))).data;
      }
      toast.show({ title: loaded ? "Listing updated" : "Listing created", tone: "success" });
      onSaved(saved);
    } catch (error) {
      setServerError(error instanceof ApiError ? error : new ApiError(0, "UNKNOWN", "Something went wrong. Please try again."));
    } finally {
      setSaving(false);
    }
  }

  async function remove() {
    if (!loaded || deleting) return;
    setDeleting(true);
    setServerError(null);
    try {
      await mutate("/properties/delete", { property_id: loaded.property_id });
      toast.show({ title: "Listing deleted", tone: "success" });
      onDeleted?.(loaded.property_id);
    } catch (error) {
      setServerError(error instanceof ApiError ? error : new ApiError(0, "UNKNOWN", "Something went wrong. Please try again."));
      setConfirmDelete(false);
    } finally {
      setDeleting(false);
    }
  }

  if (propertyId && loadError) return <ErrorState message={loadError.message} traceId={loadError.traceId} onRetry={() => setReloadCount(count => count + 1)} />;
  if (propertyId && !loaded) return <p role="status">Loading listing details...</p>;

  const stale = serverError?.code === "STALE_VERSION";
  const field = (key: keyof Draft, title: string, extra: Record<string, unknown> = {}) => (
    <TextField name={key} label={title} value={String(draft[key])} error={errors[key]} onChange={event => set(key, event.target.value as never)} {...extra} />
  );
  const Heading = propertyId ? "h2" : "h1";
  const selectClass = "min-h-11 rounded-md border border-line-input bg-surface px-3 text-body text-ink";

  return <form aria-labelledby={`${formId}-title`} noValidate onSubmit={submit} className="max-w-3xl space-y-6">
    <Heading id={`${formId}-title`} className="text-h2 font-semibold">{loaded ? "Listing details" : "New listing"}</Heading>
    {serverError && <div role="alert" className="rounded-md border border-danger p-4 text-small">
      <p className="font-medium text-danger">{stale ? "This listing was changed somewhere else. Reload it to see the latest version, then make your change again." : serverError.message}</p>
      {stale && <Button className="mt-3" variant="secondary" onClick={() => setReloadCount(count => count + 1)}>Reload listing</Button>}
    </div>}
    <fieldset className="grid gap-4 sm:grid-cols-2">
      <legend className="mb-2 text-h3 font-semibold">About the place</legend>
      {field("title", "Title", { autoFocus: !propertyId, required: true, maxLength: 160, className: "sm:col-span-2" })}
      <div className="flex flex-col gap-1.5 sm:col-span-2">
        <label htmlFor={`${formId}-description`} className="text-small font-medium text-ink">Description<span aria-hidden="true"> *</span></label>
        <textarea name="description" id={`${formId}-description`} rows={4} maxLength={5000} required value={draft.description}
          aria-invalid={errors.description ? true : undefined} aria-describedby={errors.description ? `${formId}-description-error` : undefined}
          onChange={event => set("description", event.target.value)}
          className={`rounded-md border bg-surface px-3 py-2 text-body text-ink ${errors.description ? "border-danger" : "border-line-input"}`} />
        {errors.description && <p id={`${formId}-description-error`} role="alert" className="text-caption font-medium text-danger">{errors.description}</p>}
      </div>
      <div className="flex flex-col gap-1.5">
        <label htmlFor={`${formId}-type`} className="text-small font-medium text-ink">Property type</label>
        <select id={`${formId}-type`} className={selectClass} value={draft.property_type} onChange={event => set("property_type", event.target.value)}>
          {PROPERTY_TYPES.map(kind => <option key={kind} value={kind}>{label(kind.toLowerCase())}</option>)}
        </select>
      </div>
      <div className="flex flex-col gap-1.5">
        <label htmlFor={`${formId}-status`} className="text-small font-medium text-ink">Status</label>
        <select id={`${formId}-status`} className={selectClass} value={draft.status} onChange={event => set("status", event.target.value)}>
          {STATUSES.map(status => <option key={status} value={status}>{status === "ACTIVE" ? "Active (guests can book)" : status === "DRAFT" ? "Draft (hidden)" : "Inactive (hidden)"}</option>)}
        </select>
      </div>
    </fieldset>
    <fieldset className="grid gap-4 sm:grid-cols-2">
      <legend className="mb-2 text-h3 font-semibold">Location</legend>
      {field("address_line", "Street address", { required: true, maxLength: 200, className: "sm:col-span-2" })}
      {field("city", "City", { required: true, maxLength: 80 })}
      {field("state", "State", { required: true, maxLength: 40 })}
      {field("postal_code", "Postal code", { maxLength: 16 })}
      <details className="sm:col-span-2" open={mapOpen || !!errors.latitude || !!errors.longitude}
        onToggle={event => setMapOpen(event.currentTarget.open)}>
        <summary className="inline-flex min-h-11 cursor-pointer items-center text-small font-medium text-ink">Exact map position (optional)</summary>
        <p className="mb-3 text-caption text-ink-2">Not needed to list your place. Guests find it by city and address; add coordinates only if you know them.</p>
        <div className="grid gap-4 sm:grid-cols-2">
          {field("latitude", "Latitude", { inputMode: "decimal", hint: "From -90 to 90" })}
          {field("longitude", "Longitude", { inputMode: "decimal", hint: "From -180 to 180" })}
        </div>
      </details>
    </fieldset>
    <fieldset className="grid gap-4 sm:grid-cols-3">
      <legend className="mb-2 text-h3 font-semibold">Size and price</legend>
      {field("capacity", "Guests", { required: true, inputMode: "numeric" })}
      {field("bedrooms", "Bedrooms", { required: true, inputMode: "numeric" })}
      {field("bathrooms", "Bathrooms", { required: true, inputMode: "decimal", hint: "Halves allowed, for example 1.5" })}
      {field("nightly_price", "Nightly price (USD)", { required: true, inputMode: "decimal" })}
      {field("cleaning_fee", "Cleaning fee (USD)", { required: true, inputMode: "decimal" })}
    </fieldset>
    <fieldset>
      <legend className="mb-2 text-h3 font-semibold">Amenities</legend>
      <div className="grid gap-2 sm:grid-cols-3">
        {AMENITIES.map(amenity => <label key={amenity} className="flex min-h-11 items-center gap-2 text-body">
          <input type="checkbox" className="size-4" checked={draft.amenities.includes(amenity)}
            onChange={event => set("amenities", event.target.checked ? [...draft.amenities, amenity] : draft.amenities.filter(item => item !== amenity))} />
          {label(amenity)}
        </label>)}
      </div>
      <label className="mt-4 flex min-h-11 items-center gap-2 text-body">
        <input type="checkbox" className="size-4" checked={draft.instant_book} onChange={event => set("instant_book", event.target.checked)} />
        Instant book (confirm requests without my approval)
      </label>
    </fieldset>
    <fieldset className="space-y-3">
      <legend className="mb-2 text-h3 font-semibold">Photos</legend>
      {draft.images.length === 0 && <p className="text-small text-ink-2">No photos yet.</p>}
      {draft.images.map((image, index) => <div key={index} className="grid gap-3 rounded-md border border-line p-3 sm:grid-cols-[1fr_1fr_auto]">
        <TextField name={`photo-${index}-url`} label={`Photo ${index + 1} link`} value={image.url} maxLength={500}
          error={errors.images && !image.url.trim() ? "Enter a photo link." : undefined}
          onChange={event => set("images", draft.images.map((item, i) => i === index ? { ...item, url: event.target.value } : item))} />
        <TextField name={`photo-${index}-description`} label={`Photo ${index + 1} description`} value={image.alt_text} maxLength={200}
          error={errors.images && !image.alt_text.trim() ? "Describe this photo." : undefined}
          onChange={event => set("images", draft.images.map((item, i) => i === index ? { ...item, alt_text: event.target.value } : item))} />
        <Button className="self-end" variant="ghost" onClick={() => set("images", draft.images.filter((_, i) => i !== index))}>Remove photo {index + 1}</Button>
      </div>)}
      {errors.images && <p role="alert" className="text-caption font-medium text-danger">{errors.images}</p>}
      <div className="flex flex-wrap gap-3">
        <Button variant="secondary" disabled={draft.images.length >= 20} onClick={() => set("images", [...draft.images, { url: "", alt_text: "" }])}>Add a photo</Button>
        <Button variant="secondary" aria-expanded={picking} aria-controls="demo-photo-picker" disabled={draft.images.length >= 20} onClick={() => setPicking(open => !open)}>Choose a demo photo</Button>
      </div>
      <p className="text-caption text-ink-2">Photos are added by link. Paste a link to a photo that is already online, or choose one of the demo photos.</p>
      {picking && <div id="demo-photo-picker" role="group" aria-label="Demo photos" className="grid grid-cols-2 gap-3 rounded-xl border border-line p-3 sm:grid-cols-3 lg:grid-cols-5">
        {DEMO_PHOTOS.map(photo => <button key={photo.file} type="button" aria-label={`Add demo photo: ${photo.description}`} disabled={draft.images.length >= 20}
          onClick={() => { set("images", [...draft.images, { url: `/stays/${photo.file}`, alt_text: photo.description }]); setPicking(false); }}
          className="overflow-hidden rounded-lg border border-line text-left transition-shadow hover:shadow-md focus-visible:outline-offset-2 disabled:cursor-not-allowed disabled:opacity-50">
          <img src={`/stays/${photo.file}`} alt="" loading="lazy" width={200} height={150} className="aspect-[4/3] w-full object-cover" />
          <span className="block p-2 text-caption text-ink-2">{photo.description}</span>
        </button>)}
      </div>}
    </fieldset>
    <div className="flex flex-wrap gap-3">
      <Button type="submit" loading={saving}>{loaded ? "Save changes" : "Create listing"}</Button>
      <Button variant="secondary" disabled={saving || deleting} onClick={onCancel}>Cancel</Button>
    </div>
    {loaded && onDeleted && <section aria-labelledby={`${formId}-delete`} className="rounded-md border border-line p-4">
      <h3 id={`${formId}-delete`} className="text-h3 font-semibold">Delete listing</h3>
      <p className="mt-1 text-small text-ink-2">Guests will no longer find or book it. Past reservations and reviews stay on record.</p>
      {confirmDelete ? <div className="mt-3 flex flex-wrap gap-3">
        <Button variant="danger" loading={deleting} onClick={() => void remove()}>Yes, delete this listing</Button>
        <Button autoFocus variant="secondary" disabled={deleting} onClick={() => setConfirmDelete(false)}>Keep listing</Button>
      </div> : <Button ref={deleteButton} className="mt-3" variant="danger" disabled={saving} onClick={() => setConfirmDelete(true)}>Delete listing</Button>}
    </section>}
  </form>;
}
