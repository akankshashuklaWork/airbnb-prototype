import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { TripsPage } from "./TripsPage";
import { post } from "../lib/api";
import { useWebSocket } from "../lib/useWebSocket";

vi.mock("../auth/AuthContext", () => ({
  useAuth: () => ({
    session: { token: "guest-token", user: { id: "guest-1", role: "guest" } },
    loading: false,
  }),
}));

vi.mock("../lib/api", () => ({
  ApiError: class ApiError extends Error {},
  post: vi.fn(),
}));

vi.mock("../lib/useWebSocket", () => ({
  gatewayUrl: vi.fn(() => "ws://localhost/ws"),
  useWebSocket: vi.fn(),
}));

const offeredEntry = {
  waitlist_id: "waitlist-1",
  property_id: "property-1",
  check_in: "2099-06-01",
  check_out: "2099-06-04",
  guest_count: 2,
  status: "OFFERED" as const,
  offer_expires_at: "2099-05-01T00:15:00Z",
  offer_reservation_id: "reservation-1",
};

function renderPage() {
  return render(
    <MemoryRouter>
      <TripsPage />
    </MemoryRouter>,
  );
}

describe("TripsPage waitlist actions", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(post).mockImplementation(async (path) => {
      if (path === "/waitlist/byGuest") {
        return {
          data: { entries: [offeredEntry], page: 1, page_size: 100, total: 1 },
          traceId: "trace-trips-0001",
        };
      }
      return { data: { reservation_id: "reservation-1", status: "PROCESSING" } };
    });
  });

  it("shows a live offer and submits acceptance with an idempotency key", async () => {
    renderPage();
    const accept = await screen.findByRole("button", { name: "Accept offer" });
    expect(screen.getByText(/Offer expires/)).toBeInTheDocument();
    fireEvent.click(accept);
    await waitFor(() => {
      expect(post).toHaveBeenCalledWith(
        "/waitlist/accept",
        { waitlist_id: "waitlist-1" },
        { idempotencyKey: expect.any(String) },
      );
    });
  });

  it("refreshes the waitlist when a private offer event arrives", async () => {
    renderPage();
    await screen.findByRole("button", { name: "Accept offer" });
    const options = vi.mocked(useWebSocket).mock.calls[0][0];
    act(() => options.onMessage({ type: "waitlist.offer" }));
    await waitFor(() => expect(post).toHaveBeenCalledTimes(2));
  });
});
