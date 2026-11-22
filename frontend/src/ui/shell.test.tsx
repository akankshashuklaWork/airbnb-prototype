import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { configureAxe } from "vitest-axe";
import { ConnectionBadge, ErrorBoundary, ToastProvider, useToast } from "./index";

const axe = configureAxe({ rules: { region: { enabled: false } } });
afterEach(() => vi.useRealTimers());

function Fire({ tone }: { tone?: "error" }) {
  const { show } = useToast();
  return <button onClick={() => show({ title: "Booking confirmed", description: "See your trips", tone })}>fire</button>;
}

describe("Toast", () => {
  it("announces politely, shows one toast at a time, can be dismissed and auto-hides", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    render(
      <ToastProvider durationMs={1000}>
        <Fire />
      </ToastProvider>,
    );
    expect(screen.getByRole("status")).toHaveAttribute("aria-live", "polite");
    await user.click(screen.getByText("fire"));
    await user.click(screen.getByText("fire"));
    expect(screen.getAllByTestId("toast")).toHaveLength(1);
    await user.click(screen.getByText("Dismiss"));
    expect(screen.queryByTestId("toast")).not.toBeInTheDocument();
    await user.click(screen.getByText("fire"));
    act(() => vi.advanceTimersByTime(1100));
    expect(screen.queryByTestId("toast")).not.toBeInTheDocument();
  });

  it("has no accessibility violations while showing an error toast", async () => {
    const { container } = render(
      <ToastProvider>
        <Fire tone="error" />
      </ToastProvider>,
    );
    await userEvent.click(screen.getByText("fire"));
    const results = await axe(container);
    expect(results.violations).toEqual([]);
  });
});

describe("ErrorBoundary", () => {
  it("replaces a crashing page with a friendly retry instead of a blank screen", async () => {
    vi.spyOn(console, "error").mockImplementation(() => undefined);
    let broken = true;
    function Page() {
      if (broken) throw new Error("boom");
      return <p>page ok</p>;
    }
    render(
      <ErrorBoundary>
        <Page />
      </ErrorBoundary>,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("unexpected problem");
    broken = false;
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(screen.getByText("page ok")).toBeInTheDocument();
  });
});

describe("ConnectionBadge", () => {
  it("is hidden while connected or connecting and explains the other states in words", () => {
    const { rerender } = render(<ConnectionBadge state="open" />);
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    rerender(<ConnectionBadge state="connecting" />);
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    rerender(<ConnectionBadge state="reconnecting" />);
    expect(screen.getByRole("status")).toHaveTextContent("Reconnecting");
    rerender(<ConnectionBadge state="unavailable" />);
    expect(screen.getByRole("status")).toHaveTextContent("Live updates unavailable");
  });
});
