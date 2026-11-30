import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { ApiError, post } from "../lib/api";
import { Button, ErrorState, Skeleton, TextField } from "../ui";

export const PREFERRED_AMENITIES = [
  "wifi", "kitchen", "parking", "pool", "air_conditioning", "heating", "washer", "dryer",
  "workspace", "gym", "ev_charger", "tv", "hot_tub", "bbq", "balcony", "fireplace",
] as const;
const PHONE = /^[0-9+\-() ]{7,20}$/;

interface Profile {
  name: string;
  email: string;
  since: string;
  raw: Record<string, any>;
}

interface Draft {
  first_name: string;
  last_name: string;
  name: string;
  phone: string;
  location: string;
  profile_photo_url: string;
  amenities: string[];
  max_price: string;
}

type Errors = Partial<Record<keyof Draft, string>>;

const label = (value: string) => value.replace(/_/g, " ").replace(/^\w/, first => first.toUpperCase());

function toDraft(raw: Record<string, any>): Draft {
  const preferences = raw.preferences && typeof raw.preferences === "object" ? raw.preferences : {};
  return {
    first_name: raw.first_name ?? "", last_name: raw.last_name ?? "", name: raw.name ?? "",
    phone: raw.phone ?? "", location: raw.location ?? "", profile_photo_url: raw.profile_photo_url ?? "",
    amenities: Array.isArray(preferences.amenities) ? preferences.amenities.filter((item: unknown) => typeof item === "string") : [],
    max_price: typeof preferences.max_price === "number" ? String(preferences.max_price) : "",
  };
}

export function validateProfile(draft: Draft, role: "guest" | "host"): Errors {
  const errors: Errors = {};
  const limits: [keyof Draft, number, boolean][] = role === "guest"
    ? [["first_name", 80, true], ["last_name", 80, true], ["location", 120, false], ["profile_photo_url", 500, false]]
    : [["name", 160, true], ["profile_photo_url", 500, false]];
  for (const [field, max, required] of limits) {
    const value = String(draft[field]).trim();
    if (required && !value) errors[field] = "This field is required.";
    else if (value.length > max) errors[field] = `Use at most ${max} characters.`;
  }
  if (draft.phone.trim() && !PHONE.test(draft.phone.trim())) errors.phone = "Use 7 to 20 digits, spaces or + - ( ).";
  if (role === "guest" && draft.max_price.trim()) {
    const price = draft.max_price.trim();
    if (!/^\d+(\.\d{1,2})?$/.test(price) || Number(price) < 1 || Number(price) > 10000) errors.max_price = "Enter an amount from 1 to 10000.";
  }
  return errors;
}

function updateBody(role: "guest" | "host", raw: Record<string, any>, draft: Draft) {
  const optional = (value: string) => value.trim() || null;
  const after: Record<string, unknown> = role === "guest"
    ? {
      first_name: draft.first_name.trim(), last_name: draft.last_name.trim(), phone: optional(draft.phone),
      location: optional(draft.location), profile_photo_url: optional(draft.profile_photo_url),
    }
    : { name: draft.name.trim(), phone: optional(draft.phone), profile_photo_url: optional(draft.profile_photo_url) };
  if (role === "guest") {
    const current = raw.preferences && typeof raw.preferences === "object" ? { ...raw.preferences } : {};
    const next: Record<string, unknown> = { ...current };
    const amenities = PREFERRED_AMENITIES.filter(item => draft.amenities.includes(item));
    if (amenities.length) next.amenities = amenities; else delete next.amenities;
    if (draft.max_price.trim()) next.max_price = Number(draft.max_price); else delete next.max_price;
    after.preferences = Object.keys(next).length ? next : null;
  }
  const changed: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(after)) {
    if (JSON.stringify(raw[key] ?? null) !== JSON.stringify(value)) changed[key] = value;
  }
  return changed;
}

export function Account() {
  const { session, logout } = useAuth();
  const navigate = useNavigate();
  const [profile, setProfile] = useState<Profile | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [editing, setEditing] = useState(false);
  const editButton = useRef<HTMLButtonElement>(null);
  const wasEditing = useRef(false);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [errors, setErrors] = useState<Errors>({});
  const [saveError, setSaveError] = useState<ApiError | null>(null);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState("");
  const [confirmDelete, setConfirmDelete] = useState(false);
  const deleteButton = useRef<HTMLButtonElement>(null);
  const wasConfirmingDelete = useRef(false);
  useEffect(() => {
    if (wasConfirmingDelete.current && !confirmDelete) deleteButton.current?.focus();
    wasConfirmingDelete.current = confirmDelete;
  }, [confirmDelete]);
  const [deleting, setDeleting] = useState(false);
  useEffect(() => {
    if (wasEditing.current && !editing && document.activeElement === document.body) editButton.current?.focus();
    wasEditing.current = editing;
  }, [editing]);
  const role = session?.user.role === "host" ? "host" : "guest";

  const show = useCallback((data: Record<string, any>) => {
    setProfile(role === "guest"
      ? { name: `${data.first_name} ${data.last_name}`, email: data.email, since: String(data.profile_created_datetime).slice(0, 10), raw: data }
      : { name: data.name, email: data.email, since: data.host_since, raw: data });
  }, [role]);

  const load = useCallback(async () => {
    if (!session) return;
    setError(null);
    try {
      const { data } = role === "guest"
        ? await post<any>("/guests/get", { guest_id: session.user.id })
        : await post<any>("/hosts/get", { host_id: session.user.id });
      show(data);
    } catch (e) {
      setError(e instanceof ApiError ? e : new ApiError(0, "UNKNOWN", "Something went wrong."));
    }
  }, [session, role, show]);

  useEffect(() => {
    void load();
  }, [load]);

  const set = <K extends keyof Draft>(key: K, value: Draft[K]) => {
    setDraft(previous => (previous ? { ...previous, [key]: value } : previous));
    setErrors(previous => ({ ...previous, [key]: undefined }));
  };

  async function save(event: FormEvent) {
    event.preventDefault();
    if (!session || !profile || !draft || saving) return;
    const found = validateProfile(draft, role);
    setErrors(found);
    if (Object.values(found).some(Boolean)) {
      const first = Object.keys(found)[0];
      event.currentTarget.querySelector<HTMLInputElement>(`[name="${first}"]`)?.focus();
      return;
    }
    const changed = updateBody(role, profile.raw, draft);
    if (Object.keys(changed).length === 0) { setEditing(false); return; }
    setSaving(true);
    setSaveError(null);
    try {
      const { data } = role === "guest"
        ? await post<any>("/guests/update", { guest_id: session.user.id, ...changed })
        : await post<any>("/hosts/update", { host_id: session.user.id, ...changed });
      show(data);
      setEditing(false);
      setNotice("Your profile was saved.");
    } catch (e) {
      setSaveError(e instanceof ApiError ? e : new ApiError(0, "UNKNOWN", "Something went wrong. Please try again."));
    } finally {
      setSaving(false);
    }
  }

  async function remove() {
    if (!session || deleting) return;
    setDeleting(true);
    setSaveError(null);
    try {
      await post("/guests/delete", { guest_id: session.user.id });
      logout();
      navigate("/", { replace: true });
    } catch (e) {
      setSaveError(e instanceof ApiError ? e : new ApiError(0, "UNKNOWN", "Something went wrong. Please try again."));
      setConfirmDelete(false);
      setDeleting(false);
    }
  }

  if (error) return <ErrorState message={error.message} traceId={error.traceId} onRetry={load} />;
  const raw = profile?.raw ?? {};
  const preferences = raw.preferences && typeof raw.preferences === "object" ? raw.preferences : {};
  return (
    <section className="max-w-2xl">
      <h1 className="text-h1 font-semibold">Your account</h1>
      <p role="status" className="mt-2 text-small text-ink-2">{notice}</p>
      {saveError && <p role="alert" className="mt-2 rounded-md border border-danger p-3 text-small font-medium text-danger">{saveError.message}</p>}
      {!profile ? (
        <div role="status" aria-label="Loading your account" className="mt-6 flex flex-col gap-3 rounded-xl border border-line p-6">
          <Skeleton className="h-5 w-2/3" />
          <Skeleton className="h-5 w-1/2" />
          <Skeleton className="h-5 w-1/3" />
        </div>
      ) : editing && draft ? (
        <form aria-label="Edit profile" noValidate onSubmit={save} className="mt-6 space-y-4 rounded-xl border border-line bg-surface p-6 shadow-sm">
          {role === "guest" ? <>
            <TextField name="first_name" autoFocus label="First name" required maxLength={80} value={draft.first_name} error={errors.first_name} onChange={e => set("first_name", e.target.value)} />
            <TextField name="last_name" label="Last name" required maxLength={80} value={draft.last_name} error={errors.last_name} onChange={e => set("last_name", e.target.value)} />
          </> : <TextField name="name" autoFocus label="Name" required maxLength={160} value={draft.name} error={errors.name} onChange={e => set("name", e.target.value)} />}
          <TextField label="Email" value={profile.email} disabled hint="Email cannot be changed." />
          <TextField name="phone" label="Phone" type="tel" maxLength={20} value={draft.phone} error={errors.phone} onChange={e => set("phone", e.target.value)} />
          {role === "guest" && <TextField name="location" label="Location" maxLength={120} value={draft.location} error={errors.location} onChange={e => set("location", e.target.value)} />}
          <TextField name="profile_photo_url" label="Profile photo link" maxLength={500} value={draft.profile_photo_url} error={errors.profile_photo_url} onChange={e => set("profile_photo_url", e.target.value)} />
          {role === "guest" && <fieldset>
            <legend className="mb-2 text-small font-medium text-ink">Preferred amenities</legend>
            <div className="grid gap-2 sm:grid-cols-2">
              {PREFERRED_AMENITIES.map(item => <label key={item} className="flex min-h-11 items-center gap-2 text-body">
                <input type="checkbox" className="size-4" checked={draft.amenities.includes(item)}
                  onChange={e => set("amenities", e.target.checked ? [...draft.amenities, item] : draft.amenities.filter(value => value !== item))} />
                {label(item)}
              </label>)}
            </div>
          </fieldset>}
          {role === "guest" && <TextField name="max_price" label="Usual maximum price per night (USD)" inputMode="decimal" value={draft.max_price} error={errors.max_price} hint="Optional" onChange={e => set("max_price", e.target.value)} />}
          <div className="flex flex-wrap gap-3">
            <Button type="submit" loading={saving}>Save profile</Button>
            <Button variant="secondary" disabled={saving} onClick={() => { setEditing(false); setErrors({}); setSaveError(null); }}>Cancel</Button>
          </div>
        </form>
      ) : (
        <>
          <div className="mt-6 flex items-center gap-4 rounded-xl border border-line bg-surface p-6 shadow-sm">
            <span aria-hidden="true" className="flex size-16 shrink-0 items-center justify-center rounded-full bg-accent text-h2 font-semibold text-white">{profile.name.trim().slice(0, 1).toUpperCase()}</span>
            <div className="min-w-0"><p className="text-h3 font-semibold">{role === "host" ? "Host account" : "Guest account"}</p><p className="text-small text-ink-2">Your profile details and preferences.</p></div>
          </div>
          <dl className="mt-4 divide-y divide-line break-words rounded-xl border border-line bg-surface px-6 text-body shadow-sm [&>div]:grid [&>div]:grid-cols-[8rem_minmax(0,1fr)] [&>div]:gap-4 [&>div]:py-4 sm:[&>div]:grid-cols-[12rem_minmax(0,1fr)]">
            <div><dt className="text-ink-2">Name</dt><dd>{profile.name}</dd></div>
            <div><dt className="text-ink-2">Email</dt><dd>{profile.email}</dd></div>
            <div><dt className="text-ink-2">Phone</dt><dd>{raw.phone || "Not set"}</dd></div>
            {role === "guest" && <><div><dt className="text-ink-2">Location</dt><dd>{raw.location || "Not set"}</dd></div></>}
            <div><dt className="text-ink-2">{role === "host" ? "Host since" : "Member since"}</dt><dd>{profile.since}</dd></div>
            <div><dt className="text-ink-2">Account type</dt><dd>{role === "host" ? "Host" : "Guest"}</dd></div>
            {role === "guest" && <>
              <div><dt className="text-ink-2">Preferred amenities</dt><dd>{Array.isArray(preferences.amenities) && preferences.amenities.length ? preferences.amenities.map(label).join(", ") : "None"}</dd></div>
              <div><dt className="text-ink-2">Bookings</dt><dd>{raw.booking_count ?? 0}</dd></div>
              <div><dt className="text-ink-2">Saved places</dt><dd>{raw.saved_properties_count ?? 0}</dd></div>
            </>}
            {role === "host" && raw.verification_status && <><div><dt className="text-ink-2">Verification</dt><dd>{label(String(raw.verification_status).toLowerCase())}</dd></div></>}
          </dl>
          <Button ref={editButton} className="mr-3 mt-6" onClick={() => { setDraft(toDraft(profile.raw)); setErrors({}); setNotice(""); setSaveError(null); setEditing(true); }}>Edit profile</Button>
        </>
      )}
      <Button variant="secondary" className="mt-6" onClick={logout}>
        Log out
      </Button>
      {role === "guest" && profile && !editing && <section aria-labelledby="delete-account" className="mt-8 rounded-xl border border-line p-6">
        <h2 id="delete-account" className="text-h3 font-semibold">Delete account</h2>
        <p className="mt-1 text-small text-ink-2">Your profile is removed and you are signed out. Past reservations stay on record for the hosts.</p>
        {confirmDelete ? <div className="mt-3 flex flex-wrap gap-3">
          <Button variant="danger" loading={deleting} onClick={() => void remove()}>Yes, delete my account</Button>
          <Button autoFocus variant="secondary" disabled={deleting} onClick={() => setConfirmDelete(false)}>Keep my account</Button>
        </div> : <Button ref={deleteButton} className="mt-3" variant="danger" onClick={() => setConfirmDelete(true)}>Delete account</Button>}
      </section>}
    </section>
  );
}
