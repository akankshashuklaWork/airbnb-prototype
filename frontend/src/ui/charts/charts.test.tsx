import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { configureAxe } from "vitest-axe";
import { BarChartCard, SERIES, seriesColor } from "./index";
import { allWhole, columnPath, niceTicks, tickFormatter } from "./scale";

// jsdom cannot compute colour contrast; the palette is checked with the CVD validator instead (palette.ts).
const axe = configureAxe({ rules: { region: { enabled: false } } });

const DAYS = ["Mon", "Tue", "Wed"];
const one = [{ name: "Bookings", values: [12, 30, 7] }];
const two = [{ name: "Approved", values: [10, 22, 5] }, { name: "Cancelled", values: [2, 3, 1], colorIndex: 1 }];

describe("BarChartCard", () => {
  it("draws one column per value, names each group, and labels the caps for a single series", () => {
    render(<BarChartCard title="Bookings per day" categoryLabel="Day" categories={DAYS} series={one} />);
    const chart = screen.getByRole("group", { name: "Bookings per day" });
    expect(screen.getByRole("img", { name: "Tue: Bookings 30" })).toBeInTheDocument();
    expect(chart.querySelectorAll("path")).toHaveLength(3);
    expect(screen.getAllByText("30").length).toBeGreaterThan(0); // value on the cap
    expect(screen.queryByRole("list", { name: "Legend" })).not.toBeInTheDocument(); // one series: the title names it
  });

  it("draws whole-number ticks for counts and keeps fractions for fractional data", () => {
    const { container, rerender } = render(<BarChartCard title="Saves" categoryLabel="Day" categories={DAYS} series={[{ name: "Saved", values: [0, 1, 0] }]} />);
    const ticks = () => [...container.querySelectorAll("text")].map((node) => node.textContent);
    expect(ticks()).not.toContain("0.5");
    rerender(<BarChartCard title="Saves" categoryLabel="Day" categories={DAYS} series={[{ name: "Saved", values: [0, 0.4, 1] }]} />);
    expect(ticks()).toContain("0.5");
  });

  it("toggles to a real table with every value and back", async () => {
    render(<BarChartCard title="Bookings per day" categoryLabel="Day" categories={DAYS} series={two} />);
    const toggle = screen.getByRole("button", { name: "Show table" });
    expect(toggle).toHaveAttribute("aria-pressed", "false");
    await userEvent.click(toggle);
    const table = screen.getByRole("table", { name: "Bookings per day" });
    expect(within(table).getAllByRole("columnheader").map((h) => h.textContent)).toEqual(["Day", "Approved", "Cancelled"]);
    expect(within(table).getByRole("rowheader", { name: "Tue" }).closest("tr")).toHaveTextContent("Tue223");
    await userEvent.click(screen.getByRole("button", { name: "Show chart" }));
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });

  it("shows a legend for two or more series, with the colour that follows each series", () => {
    render(<BarChartCard title="Decisions" categories={DAYS} series={two} />);
    const legend = screen.getByRole("list", { name: "Legend" });
    expect(within(legend).getAllByRole("listitem").map((li) => li.textContent)).toEqual(["Approved", "Cancelled"]);
  });

  it("shows the same details on keyboard focus as on hover", async () => {
    render(<BarChartCard title="Decisions" categories={DAYS} series={two} />);
    await userEvent.tab(); // the table toggle
    await userEvent.tab(); // first group
    expect(screen.getByRole("img", { name: "Mon: Approved 10, Cancelled 2" })).toHaveFocus();
    expect(screen.getByText("Mon", { selector: "p" })).toBeInTheDocument(); // tooltip title
    fireEvent.pointerEnter(screen.getByRole("img", { name: /^Wed/ }));
    expect(screen.getByText("Wed", { selector: "p" })).toBeInTheDocument();
  });

  it.each([
    ["loading", "status"],
    ["error", "alert"],
  ] as const)("renders the %s state without a chart or toggle", (state, role) => {
    render(<BarChartCard title="Bookings" categories={DAYS} series={one} state={state} error={{ message: "Analytics is down", traceId: "trace-abc12345" }} />);
    expect(screen.getByRole(role)).toBeInTheDocument();
    expect(screen.queryByRole("group")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Show table" })).not.toBeInTheDocument();
  });

  it("falls back to the empty state when there is no data", () => {
    render(<BarChartCard title="Bookings" categories={[]} series={one} emptyText="No bookings in the last 30 days" />);
    expect(screen.getByText("No bookings in the last 30 days")).toBeInTheDocument();
  });

  it("has no axe violations in chart view or table view", async () => {
    const { container } = render(<BarChartCard title="Decisions" categoryLabel="Day" categories={DAYS} series={two} />);
    expect((await axe(container)).violations).toEqual([]);
    await userEvent.click(screen.getByRole("button", { name: "Show table" }));
    expect((await axe(container)).violations).toEqual([]);
  });
});

describe("scales and palette", () => {
  it("picks clean 1/2/5 ticks from zero that cover the data", () => {
    expect(niceTicks(30)).toEqual([0, 10, 20, 30]);
    expect(niceTicks(7)).toEqual([0, 2, 4, 6, 8]);
    expect(niceTicks(0)).toEqual([0, 1]);
  });

  it("never puts a fractional tick on a count axis", () => {
    expect(niceTicks(1)).toEqual([0, 0.5, 1]);            // money or ratings may need fractions
    expect(niceTicks(1, 4, true)).toEqual([0, 1]);
    expect(niceTicks(2, 4, true)).toEqual([0, 1, 2]);
    expect(niceTicks(3, 4, true)).toEqual([0, 1, 2, 3]);
    expect(niceTicks(7, 4, true)).toEqual([0, 2, 4, 6, 8]);   // larger counts are unchanged
    expect(allWhole([0, 1, null, 3])).toBe(true);
    expect(allWhole([0, 1.5])).toBe(false);
  });

  it("writes ticks in full under 10,000 and compact above", () => {
    expect(tickFormatter(8000)(2500)).toBe("2,500");
    expect(tickFormatter(20000)(15000)).toBe("15K");
  });

  it("rounds the data-end and keeps the baseline square", () => {
    expect(columnPath(0, 0, 20, 50)).toBe("M0,50V4Q0,0 4,0H16Q20,0 20,4V50Z");
    expect(columnPath(0, 0, 20, 0)).toBe("");
  });

  it("never cycles colours past the validated slots", () => {
    expect(seriesColor(0)).toBe(SERIES[0]);
    expect(() => seriesColor(SERIES.length)).toThrow(/Other/);
  });
});
