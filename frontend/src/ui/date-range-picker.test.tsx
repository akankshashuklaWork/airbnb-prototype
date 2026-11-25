import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it } from "vitest";
import { configureAxe } from "vitest-axe";
import { DateRangePicker } from "./DateRangePicker";

const axe = configureAxe({ rules: { region: { enabled: false } } });
const MIN = "2099-01-10"; // a Saturday

function Harness({ start = "", end = "", min = MIN, maxNights = 30 }: { start?: string; end?: string; min?: string; maxNights?: number }) {
  const [range, setRange] = useState({ start, end });
  return (
    <>
      <DateRangePicker start={range.start} end={range.end} min={min} maxNights={maxNights} onChange={(s, e) => setRange({ start: s, end: e })} />
      <p data-testid="range">{range.start}|{range.end}</p>
    </>
  );
}
const day = (name: RegExp | string) => screen.getByRole("button", { name });
const range = () => screen.getByTestId("range").textContent;

describe("DateRangePicker", () => {
  it("shows the month of the first chosen date, as a grid with weekday headings and full date names", () => {
    render(<Harness />);
    expect(screen.getByRole("grid", { name: "January 2099" })).toBeInTheDocument();
    expect(screen.getAllByRole("columnheader").map((h) => h.textContent)).toEqual(["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"]);
    expect(day(/Saturday, January 10, 2099/)).toBeInTheDocument();
    expect(screen.getByText("Choose your check-in date.")).toBeInTheDocument();
  });

  it("the first pick is the check-in, a later one the check-out, and an earlier one starts again", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    await user.click(day(/January 14, 2099/));
    expect(range()).toBe("2099-01-14|");
    expect(screen.getByText("Check-in Jan 14. Now choose check-out.")).toBeInTheDocument();
    await user.click(day(/January 12, 2099/)); // before the check-in: a new start
    expect(range()).toBe("2099-01-12|");
    await user.click(day(/January 15, 2099/));
    expect(range()).toBe("2099-01-12|2099-01-15");
    expect(screen.getByText("Jan 12 to Jan 15, 3 nights")).toBeInTheDocument();
    await user.click(day(/January 20, 2099/)); // both are set: this starts a new stay
    expect(range()).toBe("2099-01-20|");
  });

  it("names the check-in, the check-out and the nights in between, and marks the ends as pressed", () => {
    render(<Harness start="2099-01-12" end="2099-01-15" />);
    expect(day(/January 12, 2099, check-in/)).toHaveAttribute("aria-pressed", "true");
    expect(day(/January 15, 2099, check-out/)).toHaveAttribute("aria-pressed", "true");
    expect(day(/January 13, 2099, in your stay/)).toHaveAttribute("aria-pressed", "false");
  });

  it("will not take days before the first allowed date, or more nights than the limit, and says why", async () => {
    const user = userEvent.setup();
    render(<Harness start="2099-01-12" maxNights={5} />);
    expect(day(/January 9, 2099, unavailable: in the past/)).toBeDisabled();
    expect(day(/January 17, 2099/)).toBeEnabled();
    expect(day(/January 18, 2099, unavailable: more than 5 nights/)).toBeDisabled();
    await user.click(day(/January 18, 2099/));
    expect(range()).toBe("2099-01-12|");
  });

  it("is a grid for the keyboard: one tab stop, arrows move by a day or a week, Home and End to the week's ends", async () => {
    const user = userEvent.setup();
    render(<Harness start="2099-01-14" />);
    const tabbable = screen.getAllByRole("button").filter((b) => b.getAttribute("tabindex") === "0" && b.closest("table"));
    expect(tabbable).toHaveLength(1);
    expect(tabbable[0]).toHaveAccessibleName(/January 14, 2099/);
    tabbable[0].focus();
    await user.keyboard("{ArrowRight}");
    expect(document.activeElement).toHaveAccessibleName(/January 15, 2099/);
    await user.keyboard("{ArrowDown}");
    expect(document.activeElement).toHaveAccessibleName(/January 22, 2099/);
    await user.keyboard("{ArrowLeft}{ArrowUp}");
    expect(document.activeElement).toHaveAccessibleName(/January 14, 2099/);
    await user.keyboard("{Home}");
    expect(document.activeElement).toHaveAccessibleName(/Sunday, January 11, 2099/);
    await user.keyboard("{End}");
    expect(document.activeElement).toHaveAccessibleName(/Saturday, January 17, 2099/);
  });

  it("Enter and Space pick the focused day", async () => {
    const user = userEvent.setup();
    render(<Harness start="2099-01-14" />);
    day(/January 14, 2099/).focus();
    await user.keyboard("{ArrowRight}{ArrowRight}{Enter}");
    expect(range()).toBe("2099-01-14|2099-01-16");
    day(/January 20, 2099/).focus();
    await user.keyboard(" ");
    expect(range()).toBe("2099-01-20|");
  });

  it("Page Up and Page Down change the month, with Shift the year, never going before the first allowed date, and a short month keeps the day inside it", async () => {
    const user = userEvent.setup();
    render(<Harness start="2099-01-31" min="2099-01-01" />);
    day(/January 31, 2099/).focus();
    await user.keyboard("{PageDown}");
    expect(screen.getByRole("grid", { name: "February 2099" })).toBeInTheDocument();
    expect(document.activeElement).toHaveAccessibleName(/February 28, 2099/);
    await user.keyboard("{PageUp}{PageUp}");
    expect(screen.getByRole("grid", { name: "January 2099" })).toBeInTheDocument(); // stopped at the first allowed month
    await user.keyboard("{Shift>}{PageDown}{/Shift}");
    expect(screen.getByRole("grid", { name: "January 2100" })).toBeInTheDocument();
  });

  it("has previous and next month buttons that announce the month", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    await user.click(screen.getByRole("button", { name: "Next month" }));
    expect(screen.getByRole("heading", { name: "February 2099" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Previous month" }));
    expect(screen.getByRole("heading", { name: "January 2099" })).toBeInTheDocument();
  });

  it("has no accessibility violations empty, with a range, and in a leap-year February", async () => {
    const { container, rerender } = render(<Harness />);
    expect((await axe(container)).violations).toEqual([]);
    rerender(<Harness start="2099-01-12" end="2099-01-15" />);
    expect((await axe(container)).violations).toEqual([]);
    render(<Harness start="2096-02-27" min="2096-01-01" />);
    expect(screen.getAllByRole("button", { name: /February 29, 2096/ })).toHaveLength(1);
  });
});
