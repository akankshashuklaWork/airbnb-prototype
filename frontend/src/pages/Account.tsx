import { useCallback, useEffect, useState } from "react";
import { useAuth } from "../auth/AuthContext";
import { ApiError, post } from "../lib/api";
import { Button, ErrorState, Skeleton } from "../ui";

interface Profile {
  name: string;
  email: string;
  since: string;
}

/** The signed-in person's own profile: proof that the token reaches the API and ownership checks pass. */
export function Account() {
  const { session, logout } = useAuth();
  const [profile, setProfile] = useState<Profile | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  const load = useCallback(async () => {
    if (!session) return;
    setError(null);
    try {
      if (session.user.role === "guest") {
        const { data } = await post<any>("/guests/get", { guest_id: session.user.id });
        setProfile({ name: `${data.first_name} ${data.last_name}`, email: data.email, since: String(data.profile_created_datetime).slice(0, 10) });
      } else {
        const { data } = await post<any>("/hosts/get", { host_id: session.user.id });
        setProfile({ name: data.name, email: data.email, since: data.host_since });
      }
    } catch (e) {
      setError(e instanceof ApiError ? e : new ApiError(0, "UNKNOWN", "Something went wrong."));
    }
  }, [session]);

  useEffect(() => {
    void load();
  }, [load]);

  if (error) return <ErrorState message={error.message} traceId={error.traceId} onRetry={load} />;
  return (
    <section className="max-w-xl">
      <h1 className="text-h2 font-semibold">Your account</h1>
      {profile ? (
        <dl className="mt-6 grid grid-cols-[8rem_1fr] gap-y-3 text-body">
          <dt className="text-ink-2">Name</dt>
          <dd>{profile.name}</dd>
          <dt className="text-ink-2">Email</dt>
          <dd>{profile.email}</dd>
          <dt className="text-ink-2">{session?.user.role === "host" ? "Host since" : "Member since"}</dt>
          <dd>{profile.since}</dd>
          <dt className="text-ink-2">Account type</dt>
          <dd>{session?.user.role === "host" ? "Host" : "Guest"}</dd>
        </dl>
      ) : (
        <div role="status" aria-label="Loading your account" className="mt-6 flex flex-col gap-3">
          <Skeleton className="h-5 w-2/3" />
          <Skeleton className="h-5 w-1/2" />
          <Skeleton className="h-5 w-1/3" />
        </div>
      )}
      <Button variant="secondary" className="mt-8" onClick={logout}>
        Log out
      </Button>
    </section>
  );
}
