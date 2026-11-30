import { useRef, useState, type FormEvent } from "react";
import { Link, Navigate, useLocation } from "react-router-dom";
import { homeFor, useAuth, type Role } from "../auth/AuthContext";
import { ApiError } from "../lib/api";
import { Button, TextField } from "../ui";
import { AuthShell } from "./AuthShell";

export function ServerError({ error }: { error: ApiError }) {
  return (
    <div role="alert" className="rounded-md border border-danger bg-danger-bg/40 p-3 text-small">
      <p className="font-medium text-danger">{error.message}</p>
      {error.traceId && <p className="mt-1 text-caption text-ink-2">Reference: {error.traceId}</p>}
    </div>
  );
}

export function Login() {
  const { session, login } = useAuth();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from;
  const [role, setRole] = useState<Role>("guest");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<{ email?: string; password?: string }>({});
  const [serverError, setServerError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const emailInput = useRef<HTMLInputElement>(null);
  const passwordInput = useRef<HTMLInputElement>(null);

  if (session) return <Navigate to={from ?? homeFor(session.user.role)} replace />;

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const next = {
      email: /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim()) ? undefined : "Enter a valid email address",
      password: password ? undefined : "Enter your password",
    };
    setErrors(next);
    setServerError(null);
    if (next.email || next.password) {
      (next.email ? emailInput : passwordInput).current?.focus();
      return;
    }
    setBusy(true);
    try {
      await login(email.trim(), password, role);
    } catch (error) {
      setServerError(error instanceof ApiError ? error : new ApiError(0, "UNKNOWN", "Something went wrong. Please try again."));
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthShell title="Log in" subtitle="Welcome back. Choose your account type and sign in.">
      <form onSubmit={submit} noValidate className="mt-6 flex flex-col gap-4">
        <fieldset className="flex flex-col gap-2">
          <legend className="text-small font-medium">I am a</legend>
          <div className="flex gap-3">
            {(["guest", "host"] as const).map((value) => (
              <label key={value} className="flex min-h-11 flex-1 cursor-pointer items-center gap-2 rounded-xl border border-line-input px-3 transition-colors duration-150 has-[:checked]:border-accent has-[:checked]:bg-accent-soft has-[:checked]:font-semibold">
                <input type="radio" name="role" value={value} checked={role === value} onChange={() => setRole(value)} className="accent-accent" />
                {value === "guest" ? "Guest" : "Host"}
              </label>
            ))}
          </div>
        </fieldset>
        <TextField ref={emailInput} label="Email" type="email" autoComplete="email" value={email} error={errors.email} onChange={(e) => setEmail(e.target.value)} />
        <TextField ref={passwordInput} label="Password" type="password" autoComplete="current-password" value={password} error={errors.password} onChange={(e) => setPassword(e.target.value)} />
        {serverError && <ServerError error={serverError} />}
        <Button type="submit" size="lg" loading={busy} className="w-full">
          Log in
        </Button>
      </form>
      <p className="mt-6 text-small text-ink-2">
        New here?{" "}
        <Link className="text-accent underline" to={role === "host" ? "/register/host" : "/register/guest"}>
          Sign up as a {role}
        </Link>
      </p>
    </AuthShell>
  );
}
