import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { configureAxe } from "vitest-axe";
import { FunnelCard, LineChartCard, SegmentedBarCard, STAGES, labelInk } from "./index";

const axe = configureAxe({ rules: { region: { enabled: false } } });
const DAYS = ["Nov 1", "Nov 2", "Nov 3", "Nov 4"];

describe("LineChartCard", () => {
  const two = [{ name: "Revenue", values: [120, 180, 90, 240] }, { name: "Refunds", values: [10, 0, 20, 5], colorIndex: 1 }];

  it("draws one 2px line per series and line-shaped legend keys", () => {
    render(<LineChartCard title="Revenue trend" categories={DAYS} series={two} />);
    const chart = screen.getByRole("group", { name: "Revenue trend" });
    const lines = [...chart.querySelectorAll("path")].filter((p) => p.getAttribute("fill") === "none");
    expect(lines).toHaveLength(2);
    expect(lines.every((l) => l.getAttribute("stroke-width") === "2")).toBe(true);
    expect(within(screen.getByRole("list", { name: "Legend" })).getAllByRole("listitem")).toHaveLength(2);
  });

  it("reads every point with the arrow keys, starting at the latest", async () => {
    render(<LineChartCard title="Revenue trend" categories={DAYS} series={two} />);
    await userEvent.tab(); // table toggle
    await userEvent.tab(); // plot
    expect(screen.getByText("Nov 4", { selector: "p" })).toBeInTheDocument();
    await userEvent.keyboard("{ArrowLeft}{ArrowLeft}");
    expect(screen.getByText("Nov 2", { selector: "p" })).toBeInTheDocument();
    expect(screen.getByText("180")).toBeInTheDocument();
    await userEvent.keyboard("{ArrowRight}{ArrowRight}{ArrowRight}{ArrowRight}");
    expect(screen.getByText("Nov 4", { selector: "p" })).toBeInTheDocument(); // stops at the end
  });

  it("labels only the end value of a single series", () => {
    render(<LineChartCard title="Bookings" categories={DAYS} series={[{ name: "Bookings", values: [3, 7, 4, 9] }]} />);
    expect(screen.getByText("9")).toBeInTheDocument();
    expect(screen.queryByText("7")).not.toBeInTheDocument(); // 7 is not an axis tick (0/5/10), so only a point label could show it
  });

  it("has the same values in the table view", async () => {
    render(<LineChartCard title="Revenue trend" categories={DAYS} series={two} />);
    await userEvent.click(screen.getByRole("button", { name: "Show table" }));
    expect(within(screen.getByRole("table")).getByRole("rowheader", { name: "Nov 3" }).closest("tr")).toHaveTextContent("Nov 39020");
  });

  it("leaves missing observations as gaps in the line, tooltip and table", async () => {
    render(<LineChartCard title="Ratings" categories={DAYS} series={[{ name: "Stars", values: [4, null, 5, null] }]} area />);
    const chart = screen.getByRole("group", { name: "Ratings" });
    const line = chart.querySelector('path[fill="none"]')!;
    expect(line.getAttribute("d")?.match(/M/g)).toHaveLength(2);
    expect(chart.querySelectorAll("circle")).toHaveLength(2); // two isolated observations, none at either missing date
    fireEvent.focus(screen.getByRole("img", { name: /^Ratings/ }));
    expect(screen.getByText("No observation")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Show table" }));
    expect(screen.getByRole("rowheader", { name: "Nov 2" }).closest("tr")).toHaveTextContent("No observation");
    expect(screen.getByRole("rowheader", { name: "Nov 3" }).closest("tr")).toHaveTextContent("5");
  });
});

describe("FunnelCard", () => {
  const stages = [{ name: "Views", value: 1000 }, { name: "Saves", value: 400 }, { name: "Requests", value: 120 }, { name: "Approved", value: 90 }];

  it("shows each step's count and share of the first step, in the stage ramp", () => {
    render(<FunnelCard title="Booking funnel" stages={stages} />);
    expect(screen.getByRole("img", { name: "Requests: 120, 12% of Views, 30% of Saves" })).toBeInTheDocument();
    const chart = screen.getByRole("group", { name: "Booking funnel" });
    expect([...chart.querySelectorAll("path")].map((p) => p.getAttribute("fill"))).toEqual(STAGES.slice(0, 4));
  });

  it("gives step-to-step conversion on hover and in the table", async () => {
    render(<FunnelCard title="Booking funnel" stages={stages} />);
    fireEvent.pointerEnter(screen.getByRole("img", { name: /^Approved/ }));
    expect(screen.getByText("75%")).toBeInTheDocument(); // 90 of 120
    await userEvent.click(screen.getByRole("button", { name: "Show table" }));
    expect(screen.getAllByRole("columnheader").map((h) => h.textContent)).toEqual(["Step", "Count", "% of Views", "% of previous step"]);
  });

  it("is empty when the first step is zero", () => {
    render(<FunnelCard title="Booking funnel" stages={[{ name: "Views", value: 0 }]} />);
    expect(screen.getByText("No data yet")).toBeInTheDocument();
  });

  it("keeps later activity visible with zero initial views and unavailable ratios", async () => {
    render(<FunnelCard title="Recorded activity" stages={[{ name: "Views", value: 0 }, { name: "Requests", value: 5 }]} />);
    expect(screen.getByRole("img", { name: /Requests: 5, Not available of Views/ })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Show table" }));
    expect(screen.getByRole("rowheader", { name: "Requests" }).closest("tr")).toHaveTextContent("Not available");
  });

  it("bounds bars when later activity is larger than the first stage", () => {
    render(<FunnelCard title="Recorded activity" stages={[{ name: "Views", value: 2 }, { name: "Requests", value: 5 }]} />);
    const chart = screen.getByRole("group", { name: "Recorded activity" });
    expect(screen.getByRole("img", { name: /Requests: 5, 250% of Views/ })).toBeInTheDocument();
    const width = Number(chart.getAttribute("width"));
    const paths = [...chart.querySelectorAll("path")].map(path => path.getAttribute("d")!);
    expect(paths.every(path => [...path.matchAll(/[HL]([\d.]+)/g)].every(match => Number(match[1]) <= width))).toBe(true);
  });
});

describe("SegmentedBarCard", () => {
  const parts = [{ name: "Confirmed", value: 60 }, { name: "Pending", value: 30 }, { name: "Cancelled", value: 10 }, { name: "Expired", value: 0 }];

  it("splits the whole by share, skips zero parts, and keeps every part in the legend and table", async () => {
    render(<SegmentedBarCard title="Reservation status" partLabel="Status" parts={parts} />);
    expect(screen.getByRole("img", { name: "Pending: 30, 30%" })).toBeInTheDocument();
    expect(screen.queryByRole("img", { name: /^Expired/ })).not.toBeInTheDocument();
    expect(within(screen.getByRole("list", { name: "Legend" })).getAllByRole("listitem")).toHaveLength(4);
    await userEvent.click(screen.getByRole("button", { name: "Show table" }));
    expect(screen.getByRole("rowheader", { name: "Expired" }).closest("tr")).toHaveTextContent("Expired00%");
  });

  it("prints labels in white or near-black, whichever contrasts more with the fill", () => {
    expect(labelInk("#6a4ce2")).toBe("#ffffff"); // violet
    expect(labelInk("#f2a600")).toBe("#111827"); // amber
  });
});

it("part 2 charts have no axe violations", async () => {
  const { container } = render(
    <div>
      <LineChartCard title="Revenue" categories={DAYS} series={[{ name: "Revenue", values: [1, 2, 3, 4] }]} area />
      <FunnelCard title="Funnel" stages={[{ name: "Views", value: 10 }, { name: "Requests", value: 4 }]} />
      <SegmentedBarCard title="Status" parts={[{ name: "A", value: 2 }, { name: "B", value: 1 }]} />
    </div>,
  );
  expect((await axe(container)).violations).toEqual([]);
});
