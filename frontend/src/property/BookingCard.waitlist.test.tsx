import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { BookingCard } from "./BookingCard";

const mocks = vi.hoisted(() => ({
  post: vi.fn(),
  postWithDeadline: vi.fn(),
  useWebSocket: vi.fn(),
}));

vi.mock("../auth/AuthContext", () => ({
  useAuth: () => ({
    session: { token: "guest-token", user: { id: "guest-1", role: "guest" } },
    loading: false,
  }),
}));

vi.mock("../lib/api", () => ({
  ApiError: class ApiError extends Error {},
  post: mocks.post,
}));

vi.mock("../booking/api", () => ({
  postWithDeadline: mocks.postWithDeadline,
}));

vi.mock("../lib/useWebSocket", () => ({
  gatewayUrl: vi.fn(() => "ws://localhost/ws"),
  useWebSocket: mocks.useWebSocket,
}));

describe("BookingCard waitlist action", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.postWithDeadline.mockResolvedValue({
      data: { availability_version: 3, is_available: false, conflicting_nights: ["2099-06-02"] },
    });
    mocks.post.mockResolvedValue({ data: { waitlist_id: "waitlist-1", position: 1, status: "WAITING" } });
  });

  it("joins the waitlist with the selected dates and guest count", async () => {
    render(
      <MemoryRouter>
        <BookingCard
          property={{
            property_id: "property-1",
            host_id: "host-1",
            title: "Garden cabin",
            description: "A quiet place beside the trees.",
            property_type: "CABIN",
            city: "San Jose",
            state: "CA",
            country: "US",
            capacity: 4,
            bedrooms: 2,
            bathrooms: 1.5,
            nightly_price: 120,
            cleaning_fee: 30,
            rating: 4.8,
            review_count: 7,
            amenities: ["wifi", "kitchen"],
            images: Array.from({ length: 6 }, (_, index) => ({
              url: `https://images.example.test/photo-${index + 1}.jpg`,
              alt_text: `Garden cabin photo ${index + 1}`,
            })),
            status: "ACTIVE",
            instant_book: false,
          }}
          selection={{ checkIn: "2099-06-01", checkOut: "2099-06-04", guests: 3 }}
          selectionError={null}
          onChange={vi.fn()}
        />
      </MemoryRouter>,
    );
    fireEvent.click(await screen.findByRole("button", { name: "Join waitlist" }));
    await waitFor(() => {
      expect(mocks.post).toHaveBeenCalledWith("/waitlist/join", {
        property_id: "property-1",
        check_in: "2099-06-01",
        check_out: "2099-06-04",
        guest_count: 3,
      });
    });
    expect(await screen.findByText(/You are on the waitlist/)).toBeInTheDocument();
  });
});
