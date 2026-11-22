import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { post } from "../lib/api";
import { AuthProvider, useAuth, type Role } from "./AuthContext";
import { ProtectedRoute, RoleGuard } from "./guards";

const KEY = "airbnb-prototype.session";

function loginResponse(role: Role = "guest", expiresIn = 3600) {
  return new Response(JSON.stringify({ data: { token: "tok-1", expires_in: expiresIn, user: { id: `${role}-1`, role } } }), {
    status: 200,
  });
}

function Probe() {
  const { session, loading, login, logout } = useAuth();
  return (
    <div>
      <p data-testid="who">{loading ? "loading" : session ? `${session.user.role}:${session.user.id}` : "signed-out"}</p>
      <button onClick={() => login("a@x.test", "pw-12345", "guest").catch(() => undefined)}>login</button>
      <button onClick={logout}>logout</button>
    </div>
  );
}

const renderProbe = () =>
  render(
    <AuthProvider>
      <Probe />
    </AuthProvider>,
  );

beforeEach(() => sessionStorage.clear());
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("AuthProvider", () => {
  it("logs in, keeps the session in sessionStorage and sends the token on later calls", async () => {
    const fetchMock = vi.fn().mockResolvedValueOnce(loginResponse()).mockResolvedValue(new Response(JSON.stringify({ data: {} })));
    vi.stubGlobal("fetch", fetchMock);
    renderProbe();
    await waitFor(() => expect(screen.getByTestId("who")).toHaveTextContent("signed-out"));
    await userEvent.click(screen.getByText("login"));
    await waitFor(() => expect(screen.getByTestId("who")).toHaveTextContent("guest:guest-1"));
    expect(JSON.parse(sessionStorage.getItem(KEY)!)).toMatchObject({ token: "tok-1", user: { id: "guest-1" } });
    await post("/guests/get", { guest_id: "guest-1" });
    expect(fetchMock.mock.calls[1][1].headers.Authorization).toBe("Bearer tok-1");
  });

  it("restores an unexpired session on load and ignores an expired one", async () => {
    sessionStorage.setItem(KEY, JSON.stringify({ token: "t", expiresAt: Date.now() + 60000, user: { id: "host-1", role: "host" } }));
    const first = renderProbe();
    await waitFor(() => expect(screen.getByTestId("who")).toHaveTextContent("host:host-1"));
    first.unmount();
    sessionStorage.setItem(KEY, JSON.stringify({ token: "t", expiresAt: Date.now() - 1, user: { id: "host-1", role: "host" } }));
    renderProbe();
    await waitFor(() => expect(screen.getByTestId("who")).toHaveTextContent("signed-out"));
  });

  it("logout clears the stored session; a failed login leaves the user signed out", async () => {
    sessionStorage.setItem(KEY, JSON.stringify({ token: "t", expiresAt: Date.now() + 60000, user: { id: "guest-1", role: "guest" } }));
    renderProbe();
    await waitFor(() => expect(screen.getByTestId("who")).toHaveTextContent("guest:guest-1"));
    await userEvent.click(screen.getByText("logout"));
    expect(screen.getByTestId("who")).toHaveTextContent("signed-out");
    expect(sessionStorage.getItem(KEY)).toBeNull();
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ error: { code: "UNAUTHENTICATED", message: "no" } }), { status: 401 })));
    await userEvent.click(screen.getByText("login"));
    expect(screen.getByTestId("who")).toHaveTextContent("signed-out");
  });

  it("signs out by itself when the token expires", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(loginResponse("guest", 30)));
    renderProbe();
    await waitFor(() => expect(screen.getByTestId("who")).toHaveTextContent("signed-out"));
    vi.useFakeTimers({ shouldAdvanceTime: true });
    await userEvent.setup({ advanceTimers: vi.advanceTimersByTime }).click(screen.getByText("login"));
    await waitFor(() => expect(screen.getByTestId("who")).toHaveTextContent("guest:guest-1"));
    act(() => vi.advanceTimersByTime(31000));
    expect(screen.getByTestId("who")).toHaveTextContent("signed-out");
  });

  it("signs the user out when any API call comes back 401", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValueOnce(loginResponse()).mockResolvedValue(
      new Response(JSON.stringify({ error: { code: "TOKEN_EXPIRED", message: "x" } }), { status: 401 }),
    ));
    renderProbe();
    await waitFor(() => expect(screen.getByTestId("who")).toHaveTextContent("signed-out"));
    await userEvent.click(screen.getByText("login"));
    await waitFor(() => expect(screen.getByTestId("who")).toHaveTextContent("guest:guest-1"));
    await act(async () => {
      await post("/guests/get", {}).catch(() => undefined);
    });
    expect(screen.getByTestId("who")).toHaveTextContent("signed-out");
  });
});

function renderRoutes(initial: string, role?: Role) {
  if (role) {
    sessionStorage.setItem(KEY, JSON.stringify({ token: "t", expiresAt: Date.now() + 60000, user: { id: `${role}-1`, role } }));
  }
  return render(
    <AuthProvider>
      <MemoryRouter initialEntries={[initial]}>
        <Routes>
          <Route path="/login" element={<p>login page</p>} />
          <Route element={<ProtectedRoute />}>
            <Route path="/trips" element={<p>trips page</p>} />
            <Route element={<RoleGuard role="host" />}>
              <Route path="/host" element={<p>host console</p>} />
            </Route>
          </Route>
        </Routes>
      </MemoryRouter>
    </AuthProvider>,
  );
}

describe("guards", () => {
  it("sends a signed-out visitor to /login", async () => {
    renderRoutes("/trips");
    expect(await screen.findByText("login page")).toBeInTheDocument();
    expect(screen.queryByText("trips page")).not.toBeInTheDocument();
  });

  it("lets a signed-in user through, and blocks the wrong role with an explanation (not a blank page)", async () => {
    const guest = renderRoutes("/trips", "guest");
    expect(await screen.findByText("trips page")).toBeInTheDocument();
    guest.unmount();
    renderRoutes("/host", "guest");
    expect(await screen.findByText("This page is for hosts")).toBeInTheDocument();
    expect(screen.queryByText("host console")).not.toBeInTheDocument();
  });

  it("lets a host into the host page", async () => {
    renderRoutes("/host", "host");
    expect(await screen.findByText("host console")).toBeInTheDocument();
  });
});
