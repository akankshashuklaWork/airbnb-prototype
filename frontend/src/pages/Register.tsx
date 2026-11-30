import { useEffect, useState, type FormEvent } from "react";
import { Link, Navigate } from "react-router-dom";
import { homeFor, useAuth, type Role } from "../auth/AuthContext";
import { ApiError, post } from "../lib/api";
import { Button, TextField } from "../ui";
import { ServerError } from "./Login";
import { AuthShell } from "./AuthShell";

type Field = "first_name" | "last_name" | "name" | "email" | "password";
const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

function validate(role: Role, v: Record<Field, string>): Partial<Record<Field, string>> {
  const errors: Partial<Record<Field, string>> = {};
  const required: Field[] = role === "guest" ? ["first_name", "last_name"] : ["name"];
  for (const field of required) if (!v[field].trim()) errors[field] = "This field is required";
  if (!EMAIL.test(v.email.trim())) errors.email = "Enter a valid email address";
  if (v.password.length < 8) errors.password = "Use at least 8 characters";
  else if (v.password.length > 72) errors.password = "Use at most 72 characters";
  return errors;
}

export function Register({ role }: { role: Role }) {
  const { session, login } = useAuth();
  const [values, setValues] = useState<Record<Field, string>>({ first_name: "", last_name: "", name: "", email: "", password: "" });
  const [errors, setErrors] = useState<Partial<Record<Field, string>>>({});
  const [serverError, setServerError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const [failedSubmits, setFailedSubmits] = useState(0);

  // Move focus to the first invalid field once the errors are on screen (REQ-UI-10).
  useEffect(() => {
    if (failedSubmits) document.querySelector<HTMLInputElement>('[aria-invalid="true"]')?.focus();
  }, [failedSubmits]);

  if (session) return <Navigate to={homeFor(session.user.role)} replace />;
  const set = (field: Field) => (e: React.ChangeEvent<HTMLInputElement>) => setValues({ ...values, [field]: e.target.value });

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const found = validate(role, values);
    setErrors(found);
    setServerError(null);
    if (Object.keys(found).length) {
      setFailedSubmits((n) => n + 1);
      return;
    }
    setBusy(true);
    const email = values.email.trim();
    const body =
      role === "guest"
        ? { first_name: values.first_name.trim(), last_name: values.last_name.trim(), email, password: values.password }
        : { name: values.name.trim(), email, password: values.password };
    try {
      await post(role === "guest" ? "/guests/create" : "/hosts/create", body);
      await login(email, values.password, role); // registering signs the person in; the redirect above then runs
    } catch (error) {
      if (error instanceof ApiError && error.code === "DUPLICATE_EMAIL") {
        setErrors({ email: "That email already has an account. Try logging in." });
        setFailedSubmits((n) => n + 1);
      } else if (error instanceof ApiError && error.code === "VALIDATION_ERROR") {
        const fields = (error.details as { fields?: { field: string; message: string }[] } | undefined)?.fields ?? [];
        const mapped: Partial<Record<Field, string>> = {};
        for (const f of fields) if (f.field in values) mapped[f.field as Field] = f.message;
        setErrors(mapped);
        if (Object.keys(mapped).length) setFailedSubmits((n) => n + 1);
        else setServerError(error);
      } else {
        setServerError(error instanceof ApiError ? error : new ApiError(0, "UNKNOWN", "Something went wrong. Please try again."));
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthShell
      title={role === "guest" ? "Create your guest account" : "Become a host"}
      subtitle={role === "guest" ? "Book stays, message hosts and get recommendations from the assistant." : "List your place and answer booking requests."}
    >
      <form onSubmit={submit} noValidate className="mt-6 flex flex-col gap-4">
        {role === "guest" ? (
          <>
            <TextField label="First name" autoComplete="given-name" value={values.first_name} error={errors.first_name} onChange={set("first_name")} />
            <TextField label="Last name" autoComplete="family-name" value={values.last_name} error={errors.last_name} onChange={set("last_name")} />
          </>
        ) : (
          <TextField label="Name" autoComplete="name" value={values.name} error={errors.name} onChange={set("name")} />
        )}
        <TextField label="Email" type="email" autoComplete="email" value={values.email} error={errors.email} onChange={set("email")} />
        <TextField label="Password" type="password" autoComplete="new-password" hint="8 to 72 characters" value={values.password} error={errors.password} onChange={set("password")} />
        {serverError && <ServerError error={serverError} />}
        <Button type="submit" size="lg" loading={busy} className="w-full">
          Sign up
        </Button>
      </form>
      <p className="mt-6 text-small text-ink-2">
        Already have an account?{" "}
        <Link className="text-accent underline" to="/login">
          Log in
        </Link>
      </p>
    </AuthShell>
  );
}
