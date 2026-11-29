import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AccountNav } from "../auth/AccountNav";
import { AuthProvider } from "../auth/AuthContext";
import { UnseenProvider } from "../auth/Unseen";
import { toastFor } from "../auth/LiveUpdates";
import { ProtectedRoute, RoleGuard } from "../auth/guards";
import { fail, log, ok, server } from "../test/helpers";
import { ToastProvider } from "../ui";
import { Account } from "./Account";
import { HostConsole } from "../host/HostConsole";

beforeEach(() => sessionStorage.clear());

describe("Account, header and live updates", () => {
  const signedIn = (role: "guest" | "host") =>
    sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({ token: "tok", expiresAt: Date.now() + 60000, user: { id: `${role}-1`, role } }));

  it("shows the guest's own profile fetched with their token", async () => {
    signedIn("guest");
    server({ "/guests/get": () => ok({ first_name: "Asha", last_name: "Rao", email: "asha@example.test", profile_created_datetime: "2026-11-14T00:00:00.000Z" }) });
    render(<AuthProvider><MemoryRouter><Account /></MemoryRouter></AuthProvider>);
    expect(await screen.findByText("Asha Rao")).toBeInTheDocument();
    expect(log.calls[0]).toEqual({ path: "/guests/get", body: { guest_id: "guest-1" } });
    expect(screen.getByText("2026-11-14")).toBeInTheDocument();
  });

  it("shows a host profile, and an error with retry when the API fails", async () => {
    signedIn("host");
    server({ "/hosts/get": () => fail(503, "DATABASE_UNAVAILABLE", "Database unavailable") });
    render(<AuthProvider><MemoryRouter><Account /></MemoryRouter></AuthProvider>);
    expect(await screen.findByText("Database unavailable")).toBeInTheDocument();
    server({ "/hosts/get": () => ok({ name: "Dev Patel", email: "dev@example.test", host_since: "2026-11-14" }) });
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("Dev Patel")).toBeInTheDocument();
    expect(screen.getByText("Host since")).toBeInTheDocument();
  });

  it("shows login/sign-up when signed out, and role-aware links with log out when signed in", async () => {
    const out = render(<AuthProvider><MemoryRouter><ul><AccountNav /></ul></MemoryRouter></AuthProvider>);
    expect(await screen.findByRole("link", { name: "Log in" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Log out" })).not.toBeInTheDocument();
    out.unmount();
    signedIn("host");
    vi.stubGlobal("WebSocket", class { onopen = null; onclose = null; onmessage = null; send() {} close() {} });
    render(<AuthProvider><ToastProvider><UnseenProvider><MemoryRouter><ul><AccountNav /></ul></MemoryRouter></UnseenProvider></ToastProvider></AuthProvider>);
    expect(await screen.findByRole("link", { name: "Host console" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Account menu" }));
    await userEvent.click(screen.getByRole("button", { name: "Log out" }));
    await waitFor(() => expect(screen.getByRole("link", { name: "Log in" })).toBeInTheDocument());
  });

  it("keeps guests out of the host console", async () => {
    signedIn("guest");
    render(
      <AuthProvider>
        <MemoryRouter initialEntries={["/host"]}>
          <Routes>
            <Route element={<ProtectedRoute />}>
              <Route element={<RoleGuard role="host" />}>
                <Route path="/host" element={<HostConsole />} />
              </Route>
            </Route>
          </Routes>
        </MemoryRouter>
      </AuthProvider>,
    );
    expect(await screen.findByText("This page is for hosts")).toBeInTheDocument();
  });

  it("turns only important pushes into friendly toasts, never raw status values", () => {
    expect(toastFor({ type: "booking.status", data: { status: "CONFIRMED" } })?.title).toBe("Your booking is confirmed");
    expect(toastFor({ type: "booking.status", data: { status: "DECLINED" } })?.title).toBe("Your request was declined");
    expect(toastFor({ type: "booking.status", data: { status: "PENDING" } })).toBeNull();
    expect(toastFor({ type: "waitlist.offer" })?.title).toBe("Dates are available again");
    expect(toastFor({ type: "waitlist.expired" })?.title).toBe("Your waitlist offer expired");
    expect(toastFor({ type: "message.new" })?.title).toBe("You have a new message");
    expect(toastFor({ type: "presence", data: { count: 3 } })).toBeNull();
    expect(toastFor(null)).toBeNull();
  });
});

