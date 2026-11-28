import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { configureAxe } from "vitest-axe";
import { DesignShowcase } from "../pages/DesignShowcase";
import {
  AGENT_SPECS,
  Button,
  ErrorState,
  FilterChip,
  IconButton,
  PropertyCard,
  RESERVATION_SPECS,
  Rating,
  StatusPill,
  TextField,
  formatUsd,
  rejectionMessage,
  type AgentStatus,
  type ReservationStatus,
} from "./index";

// jsdom cannot compute colour contrast, so contrast is covered by the token table (ui-spec 7.2), not this scan.
const axe = configureAxe({ rules: { region: { enabled: false } } });

describe("Button", () => {
  it("is disabled and busy while loading", () => {
    render(<Button loading>Save</Button>);
    const btn = screen.getByRole("button", { name: /save/i });
    expect(btn).toBeDisabled();
    expect(btn).toHaveAttribute("aria-busy", "true");
  });

  it("calls onClick when enabled", async () => {
    const onClick = vi.fn();
    render(<Button onClick={onClick}>Go</Button>);
    await userEvent.click(screen.getByRole("button", { name: "Go" }));
    expect(onClick).toHaveBeenCalledTimes(1);
  });
});

describe("IconButton", () => {
  it("exposes its required label as the accessible name", () => {
    render(<IconButton label="Add item">+</IconButton>);
    expect(screen.getByRole("button", { name: "Add item" })).toBeInTheDocument();
  });
});

describe("TextField", () => {
  it("links label, hint and error for assistive technology", () => {
    render(<TextField label="Email" hint="We never share it" error="Enter a valid email" />);
    const input = screen.getByLabelText("Email");
    expect(input).toHaveAttribute("aria-invalid", "true");
    const describedBy = input.getAttribute("aria-describedby") ?? "";
    expect(describedBy.split(" ")).toHaveLength(2);
    expect(screen.getByRole("alert")).toHaveTextContent("Enter a valid email");
  });

  it("is not marked invalid without an error", () => {
    render(<TextField label="City" />);
    expect(screen.getByLabelText("City")).not.toHaveAttribute("aria-invalid");
  });
});

describe("FilterChip", () => {
  it("reports and toggles its pressed state", async () => {
    const onChange = vi.fn();
    render(<FilterChip pressed={false} onPressedChange={onChange}>With kitchen</FilterChip>);
    const chip = screen.getByRole("button", { name: "With kitchen" });
    expect(chip).toHaveAttribute("aria-pressed", "false");
    await userEvent.click(chip);
    expect(onChange).toHaveBeenCalledWith(true);
  });
});

describe("StatusPill (REQ-UI-05: never show raw database values)", () => {
  const reservationStates = Object.keys(RESERVATION_SPECS) as ReservationStatus[];
  const agentStates = Object.keys(AGENT_SPECS) as AgentStatus[];

  it.each(reservationStates)("reservation %s renders a friendly label", (status) => {
    const { container } = render(<StatusPill kind="reservation" status={status} showHelper />);
    expect(container.textContent).toContain(RESERVATION_SPECS[status].label);
    expect(container.textContent).not.toContain(status); // the raw enum value must never appear
  });

  it.each(agentStates)("agent %s renders a friendly label", (status) => {
    const { container } = render(<StatusPill kind="agent" status={status} />);
    expect(container.textContent).toBe(AGENT_SPECS[status].label);
    expect(container.textContent).not.toContain("_"); // e.g. TIMED_OUT
  });

  it("covers the five required booking labels and five agent labels", () => {
    const labels = reservationStates.map((s) => RESERVATION_SPECS[s].label);
    for (const wanted of ["Requested", "Approved", "Declined", "Cancelled", "Unavailable"]) expect(labels).toContain(wanted);
    expect(agentStates.map((s) => AGENT_SPECS[s].label)).toEqual(["Waiting", "Processing", "Completed", "Timed out", "Failed"]);
  });

  it("turns rejection reason codes into plain language", () => {
    expect(rejectionMessage("DATES_UNAVAILABLE")).toBe("These dates just got booked");
    expect(rejectionMessage("SOMETHING_NEW")).toBe("We couldn't book these dates");
  });
});

describe("Rating and price", () => {
  it("gives a text alternative for the star rating", () => {
    render(<Rating value={4.7} count={63} />);
    expect(screen.getByRole("img", { name: "Rated 4.7 out of 5 from 63 reviews" })).toBeInTheDocument();
  });

  it("shows New when there are no reviews", () => {
    render(<Rating value={0} count={0} />);
    expect(screen.getByRole("img", { name: "New listing, no reviews yet" })).toBeInTheDocument();
  });

  it("formats whole and fractional prices", () => {
    expect(formatUsd(189)).toBe("$189");
    expect(formatUsd(142.5)).toBe("$142.50");
  });
});

describe("PropertyCard", () => {
  const props = {
    id: "property-1", title: "Sunny 1BR", city: "San Jose", state: "CA", category: "Apartment - 3 guests",
    nightlyPrice: 189, rating: 4.7, reviewCount: 63, href: "/property/property-1",
  };

  it("shows location, price and a link to the listing", () => {
    render(<PropertyCard {...props} saved={false} onToggleSave={() => undefined} />);
    expect(screen.getByRole("link", { name: "San Jose, CA" })).toHaveAttribute("href", "/property/property-1");
    expect(screen.getByText("$189")).toBeInTheDocument();
  });

  it("toggles saved state with an accessible, pressed-aware heart", async () => {
    const onToggle = vi.fn();
    render(<PropertyCard {...props} saved={false} onToggleSave={onToggle} />);
    const heart = screen.getByRole("button", { name: "Save Sunny 1BR" });
    expect(heart).toHaveAttribute("aria-pressed", "false");
    await userEvent.click(heart);
    expect(onToggle).toHaveBeenCalledWith("property-1", true);
  });

  it("offers removal when already saved", () => {
    render(<PropertyCard {...props} saved onToggleSave={() => undefined} />);
    expect(screen.getByRole("button", { name: "Remove Sunny 1BR from saved" })).toHaveAttribute("aria-pressed", "true");
  });

  it("uses a generated fallback when a listing image cannot load", () => {
    render(<PropertyCard {...props} imageUrl="https://images.example.test/broken.jpg" saved={false} onToggleSave={() => undefined} />);
    const image = screen.getByRole("img", { name: "Photo of Sunny 1BR" });
    fireEvent.error(image);
    expect(image.getAttribute("src")).toContain("data:image/svg+xml");
  });
});

describe("ErrorState", () => {
  it("offers retry and shows the trace id", async () => {
    const onRetry = vi.fn();
    render(<ErrorState message="Could not load" traceId="trace-abc12345-0000" onRetry={onRetry} />);
    expect(screen.getByRole("alert")).toBeInTheDocument();
    expect(screen.getByText("trace-abc12345-0000")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });
});

describe("Accessibility scan sanity check", () => {
  it("really detects problems: an unlabeled icon-only button and an unlabeled input are flagged", async () => {
    const { container } = render(
      <main>
        <h1>Broken on purpose</h1>
        <button type="button"></button>
        <input type="text" />
      </main>,
    );
    const results = await axe(container);
    const ids = results.violations.map((v) => v.id);
    expect(ids).toContain("button-name");
    expect(ids).toContain("label");
  });
});

describe("Design showcase page", () => {
  it("has exactly one h1 and no automated accessibility violations", async () => {
    const { container } = render(
      <main>
        <DesignShowcase />
      </main>,
    );
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    const results = await axe(container);
    expect(results.violations).toEqual([]); // on failure the diff lists each violated rule
  });
});
