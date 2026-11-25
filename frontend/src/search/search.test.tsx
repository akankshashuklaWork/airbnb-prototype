import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useLocation } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ok, server } from "../test/helpers";
import { configureAxe } from "vitest-axe";
import { CompactSearch } from "./CompactSearch";
import { HeaderSearch } from "./HeaderSearch";
import { SearchBar } from "./SearchBar";
import { EMPTY, MAX_NIGHTS, readSearch, summary, toQuery, validate, type Search } from "./params";

beforeEach(() => server({ "/properties/facets": () => ok({ cities: [] }) })); // these tests are not about suggestions
const axe = configureAxe({ rules: { region: { enabled: false } } });
const IN = "2099-01-10";
const OUT = "2099-01-12";

describe("search params", () => {
  it("round-trips through the address and drops anything half-filled or out of range", () => {
    const s: Search = { city: " San Jose ", checkIn: IN, checkOut: OUT, guests: 3 };
    expect(toQuery(s)).toBe(`city=San+Jose&check_in=${IN}&check_out=${OUT}&guests=3`);
    expect(readSearch(new URLSearchParams(toQuery(s)))).toEqual({ ...s, city: "San Jose" });
    expect(toQuery({ ...EMPTY, checkIn: IN })).toBe("");
    expect(readSearch(new URLSearchParams("guests=99&check_in=junk&city=" + "x".repeat(200)))).toEqual({
      city: "x".repeat(80), checkIn: "", checkOut: "", guests: 0,
    });
  });

  it("refuses what the property search would refuse, in words", () => {
    const base = { ...EMPTY, checkIn: IN, checkOut: OUT };
    expect(validate(base, "2098-01-01")).toBeNull();
    expect(validate({ ...EMPTY, checkIn: IN }, "2098-01-01")).toMatch(/both/);
    expect(validate({ ...base, checkOut: IN }, "2098-01-01")).toMatch(/after check-in/);
    expect(validate({ ...base, checkIn: "2000-01-01", checkOut: "2000-01-03" }, "2098-01-01")).toMatch(/past/);
    expect(validate({ ...base, checkOut: "2099-03-01" }, "2098-01-01")).toContain(`${MAX_NIGHTS} nights`);
    expect(validate(EMPTY)).toBeNull();
  });

  it("summarises for the pill", () => {
    expect(summary(EMPTY)).toEqual({ where: "Anywhere", checkIn: "Add date", checkOut: "Add date", guests: "Add guests" });
    expect(summary({ city: "Paris", checkIn: IN, checkOut: OUT, guests: 1 })).toEqual({ where: "Paris", checkIn: "Jan 10", checkOut: "Jan 12", guests: "1 guest" });
  });
});

describe("desktop SearchBar", () => {
  it("shows the five parts and the chosen values", () => {
    render(<SearchBar value={{ city: "Paris", checkIn: IN, checkOut: OUT, guests: 2 }} onSearch={() => {}} />);
    const form = screen.getByRole("search", { name: "Search stays" });
    for (const name of [/Where/, /Check-in/, /Check-out/, /Guests/]) expect(within(form).getByRole("button", { name })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Where: Paris/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Check-in: Jan 10/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Search" })).toHaveAttribute("type", "submit");
  });

  it("is operable by keyboard alone: Tab between parts, Enter moves on, Esc closes and returns focus", async () => {
    const user = userEvent.setup();
    render(<SearchBar value={EMPTY} onSearch={() => {}} />);
    const where = screen.getByRole("button", { name: /Where/ });
    await user.tab();
    expect(where).toHaveFocus();
    await user.keyboard("{Enter}");
    expect(where).toHaveAttribute("aria-expanded", "true");
    const input = screen.getByRole("combobox", { name: "Where" });
    expect(input).toHaveFocus();
    await user.keyboard("Lisbon{Enter}");
    expect(screen.getByLabelText("Check-in date")).toHaveFocus();
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Check-in/ })).toHaveFocus();
    expect(screen.getByRole("button", { name: /Where: Lisbon/ })).toBeInTheDocument();
    await user.tab();
    expect(screen.getByRole("button", { name: /Check-out/ })).toHaveFocus();
  });

  it("opens one panel at a time and closes it on a click elsewhere", async () => {
    const user = userEvent.setup();
    render(<><SearchBar value={EMPTY} onSearch={() => {}} /><p>elsewhere</p></>);
    await user.click(screen.getByRole("button", { name: /Where/ }));
    await user.click(screen.getByRole("button", { name: /Guests/ }));
    expect(screen.getAllByRole("dialog")).toHaveLength(1);
    expect(screen.getByRole("dialog", { name: "Guests" })).toBeInTheDocument();
    await user.click(screen.getByText("elsewhere"));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("picking a check-in moves to check-out, and a check-out before the new check-in is cleared", async () => {
    const user = userEvent.setup();
    render(<SearchBar value={{ ...EMPTY, checkIn: IN, checkOut: OUT }} onSearch={() => {}} />);
    await user.click(screen.getByRole("button", { name: /Check-in/ }));
    fireEvent.change(screen.getByLabelText("Check-in date"), { target: { value: "2099-02-01" } });
    expect(screen.getByLabelText("Check-out date")).toHaveValue("");
    expect(screen.getByLabelText("Check-out date")).toHaveAttribute("min", "2099-02-01");
  });

  it("keeps guests between 1 and 16 with the stepper", async () => {
    const user = userEvent.setup();
    render(<SearchBar value={{ ...EMPTY, guests: 15 }} onSearch={() => {}} />);
    await user.click(screen.getByRole("button", { name: /Guests/ }));
    await user.click(screen.getByRole("button", { name: "More guests" }));
    expect(screen.getByRole("button", { name: "More guests" })).toBeDisabled();
    expect(screen.getByRole("status")).toHaveTextContent("16");
    for (let i = 0; i < 15; i++) if (!screen.getByRole("button", { name: "Fewer guests" }).hasAttribute("disabled")) await user.click(screen.getByRole("button", { name: "Fewer guests" }));
    expect(screen.getByRole("button", { name: "Fewer guests" })).toBeDisabled();
    expect(screen.getByRole("status")).toHaveTextContent("1");
  });

  it("searches with what was chosen, and shows the problem instead when the dates are wrong", async () => {
    const user = userEvent.setup();
    const onSearch = vi.fn();
    render(<SearchBar value={EMPTY} onSearch={onSearch} />);
    await user.click(screen.getByRole("button", { name: /Where/ }));
    await user.keyboard("  Rome  ");
    await user.click(screen.getByRole("button", { name: /Check-in/ }));
    fireEvent.change(screen.getByLabelText("Check-in date"), { target: { value: IN } });
    fireEvent.change(screen.getByLabelText("Check-out date"), { target: { value: IN } });
    await user.click(screen.getByRole("button", { name: "Search" }));
    expect(screen.getByRole("alert")).toHaveTextContent("after check-in");
    expect(onSearch).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: /Check-out/ }));
    fireEvent.change(screen.getByLabelText("Check-out date"), { target: { value: OUT } });
    await user.click(screen.getByRole("button", { name: "Search" }));
    expect(onSearch).toHaveBeenCalledWith({ city: "Rome", checkIn: IN, checkOut: OUT, guests: 0 });
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("has no accessibility violations closed or with a panel open", async () => {
    const user = userEvent.setup();
    const { container } = render(<SearchBar value={EMPTY} onSearch={() => {}} />);
    expect((await axe(container)).violations).toEqual([]);
    await user.click(screen.getByRole("button", { name: /Where/ }));
    expect((await axe(container)).violations).toEqual([]);
  });
});

describe("compact search", () => {
  it("is one pill; tapping it opens a full-screen sheet with the fields stacked and focus inside", async () => {
    const user = userEvent.setup();
    render(<CompactSearch value={EMPTY} onSearch={() => {}} />);
    const pill = screen.getByRole("button", { name: /Where to\?/ });
    expect(pill).toHaveTextContent("Where to? · Any dates · Guests");
    await user.click(pill);
    const sheet = screen.getByRole("dialog", { name: "Search stays" });
    expect(sheet).toHaveAttribute("aria-modal", "true");
    expect(within(sheet).getByLabelText("Where")).toHaveFocus();
    for (const name of ["Where", "Check-in", "Check-out", "Guests"]) expect(within(sheet).getByLabelText(name)).toBeInTheDocument();
    expect(within(sheet).getByRole("button", { name: "Search" })).toBeInTheDocument();
  });

  it("renders the sheet on the page itself, not inside the header (whose blur would shrink a fixed sheet to the header)", async () => {
    const user = userEvent.setup();
    render(<header><CompactSearch value={EMPTY} onSearch={() => {}} /></header>);
    await user.click(screen.getByRole("button", { name: /Where to\?/ }));
    expect(screen.getByRole("dialog", { name: "Search stays" }).parentElement).toBe(document.body);
  });

  it("keeps Tab inside the sheet and Esc closes it and returns focus to the pill", async () => {
    const user = userEvent.setup();
    render(<CompactSearch value={EMPTY} onSearch={() => {}} />);
    await user.click(screen.getByRole("button", { name: /Where to\?/ }));
    await user.tab({ shift: true });
    expect(screen.getByRole("button", { name: "Close search" })).toHaveFocus();
    await user.tab({ shift: true }); // from the first control: wraps to the last one, not out of the sheet
    expect(screen.getByRole("button", { name: "Search" })).toHaveFocus();
    await user.tab();
    expect(screen.getByRole("button", { name: "Close search" })).toHaveFocus();
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Where to\?/ })).toHaveFocus();
  });

  it("searches, closes the sheet and shows the search in the pill; a bad range shows the problem and stays open", async () => {
    const user = userEvent.setup();
    const onSearch = vi.fn();
    render(<CompactSearch value={EMPTY} onSearch={onSearch} />);
    await user.click(screen.getByRole("button", { name: /Where to\?/ }));
    await user.type(screen.getByLabelText("Where"), "Oslo");
    fireEvent.change(screen.getByLabelText("Check-in"), { target: { value: IN } });
    await user.click(screen.getByRole("button", { name: "Search" }));
    expect(screen.getByRole("alert")).toHaveTextContent("both");
    expect(onSearch).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText("Check-out"), { target: { value: OUT } });
    await user.type(screen.getByLabelText("Guests"), "2");
    await user.click(screen.getByRole("button", { name: "Search" }));
    expect(onSearch).toHaveBeenCalledWith({ city: "Oslo", checkIn: IN, checkOut: OUT, guests: 2 });
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("shows the current search in the pill and has no accessibility violations open", async () => {
    const user = userEvent.setup();
    const { container } = render(<CompactSearch value={{ city: "Paris", checkIn: IN, checkOut: OUT, guests: 2 }} onSearch={() => {}} />);
    expect(screen.getByRole("button", { name: /Paris/ })).toHaveTextContent("Paris · Jan 10 – Jan 12 · 2 guests");
    await user.click(screen.getByRole("button", { name: /Paris/ }));
    expect((await axe(container)).violations).toEqual([]);
  });
});

describe("HeaderSearch", () => {
  const Where = () => <p data-testid="where">{useLocation().pathname + useLocation().search}</p>;

  it("starts from the address and writes the new search to it", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/account?city=Paris&guests=3"]}>
        <HeaderSearch />
        <Where />
      </MemoryRouter>,
    );
    const bar = screen.getByRole("search", { name: "Search stays" });
    expect(within(bar).getByRole("button", { name: /Where: Paris/ })).toBeInTheDocument();
    expect(within(bar).getByRole("button", { name: /Guests: 3 guests/ })).toBeInTheDocument();
    await user.click(within(bar).getByRole("button", { name: /Where/ }));
    await user.clear(screen.getByRole("combobox", { name: "Where" }));
    await user.keyboard("Rome");
    await user.click(within(bar).getByRole("button", { name: "Search" }));
    expect(screen.getByTestId("where")).toHaveTextContent("/?city=Rome&guests=3");
  });
});
