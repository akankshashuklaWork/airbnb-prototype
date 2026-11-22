import type { ReactNode } from "react";
import { Link, Navigate, Outlet, useLocation } from "react-router-dom";
import { EmptyState, Skeleton } from "../ui";
import { homeFor, useAuth, type Role } from "./AuthContext";

/** Private pages: signed-out visitors go to /login and come back after signing in. */
export function ProtectedRoute({ children }: { children?: ReactNode }) {
  const { session, loading } = useAuth();
  const location = useLocation();
  if (loading) return <Skeleton className="h-40 w-full" />;
  if (!session) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  return <>{children ?? <Outlet />}</>;
}

/** Pages for one role only. Must be placed inside ProtectedRoute. */
export function RoleGuard({ role, children }: { role: Role; children?: ReactNode }) {
  const { session } = useAuth();
  if (session && session.user.role !== role) {
    return (
      <EmptyState
        title={role === "host" ? "This page is for hosts" : "This page is for guests"}
        description="You are signed in with a different kind of account."
        action={
          <Link className="text-accent underline" to={homeFor(session.user.role)}>
            Go to your home page
          </Link>
        }
      />
    );
  }
  return <>{children ?? <Outlet />}</>;
}
