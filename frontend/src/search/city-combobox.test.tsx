import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { configureAxe } from "vitest-axe";
import { log, ok, server } from "../test/helpers";
import { CityCombobox } from "./CityCombobox";
import { CompactSearch } from "./CompactSearch";
import { SearchBar } from "./SearchBar";
import { EMPTY } from "./params";

const axe = configureAxe({ rules: { region: { enabled: false } } });
const CITIES = [{ city: "San Jose", state: "CA", count: 3 }, { city: "San Francisco", state: "CA", count: 1 }, { city: "Santa Cruz", state: "CA", count: 1 }];
const answer = (body: any) => ok({ cities: body.city ? CITIES.filter((c) => c.city.toLowerCase().startsWith(body.city.toLowerCase())) : CITIES });

beforeEach(() => server({ "/properties/facets": answer }));
afterEach(() => vi.unstubAllGlobals());

function Harness({ onDone = () => {} }: { onDone?: () => void }) {
  const [city, setCity] = useState("");
  return <><CityCombobox label="Where" value={city} onChange={setCity} onDone={onDone} /><span data-testid="city">{city}</span></>;
}
const box = () => screen.getByRole("combobox", { name: "Where" });
const options = () => screen.queryAllByRole("option").map((o) => o.textContent);

describe("CityCombobox", () => {
  it("offers the cities with most listings on focus, and narrows them as the guest types", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    await user.click(box());
    await waitFor(() => expect(options()).toEqual(["San Jose, CA3 places", "San Francisco, CA1 place", "Santa Cruz, CA1 place"]));
    expect(log.calls.at(-1)).toEqual({ path: "/properties/facets", body: {} });
    await user.type(box(), "san f");
    await waitFor(() => expect(options()).toEqual(["San Francisco, CA1 place"]));
    expect(log.calls.at(-1)?.body).toEqual({ city: "san f" });
  });

  it("is a combobox with a labelled list, and says how many suggestions there are", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    await user.click(box());
    await waitFor(() => expect(options()).toHaveLength(3));
    expect(box()).toHaveAttribute("aria-expanded", "true");
    expect(box()).toHaveAttribute("aria-autocomplete", "list");
    expect(screen.getByRole("listbox", { name: "Where suggestions" })).toHaveAttribute("id", box().getAttribute("aria-controls"));
    expect(screen.getByRole("status")).toHaveTextContent("3 suggestions");
  });

  it("moves through the list with the arrow keys (wrapping), picks with Enter and tells the field it is done", async () => {
    const user = userEvent.setup();
    const done = vi.fn();
    render(<Harness onDone={done} />);
    await user.click(box());
    await waitFor(() => expect(options()).toHaveLength(3));
    await user.keyboard("{ArrowDown}{ArrowDown}");
    expect(screen.getAllByRole("option")[1]).toHaveAttribute("aria-selected", "true");
    expect(box()).toHaveAttribute("aria-activedescendant", screen.getAllByRole("option")[1].id);
    await user.keyboard("{ArrowDown}{ArrowDown}"); // 2 -> 0
    expect(screen.getAllByRole("option")[0]).toHaveAttribute("aria-selected", "true");
    await user.keyboard("{ArrowUp}"); // wraps back to the last
    expect(screen.getAllByRole("option")[2]).toHaveAttribute("aria-selected", "true");
    await user.keyboard("{Enter}");
    expect(screen.getByTestId("city")).toHaveTextContent("Santa Cruz");
    expect(done).toHaveBeenCalledTimes(1);
    expect(screen.queryAllByRole("option")).toEqual([]);
  });

  it("Enter on the guest's own text keeps it and moves on; a click on a suggestion picks it", async () => {
    const user = userEvent.setup();
    const done = vi.fn();
    render(<Harness onDone={done} />);
    await user.type(box(), "Lisbon{Enter}");
    expect(screen.getByTestId("city")).toHaveTextContent("Lisbon");
    expect(done).toHaveBeenCalledTimes(1);
    await user.clear(box());
    await user.click(box());
    await waitFor(() => expect(options()).toHaveLength(3));
    await user.click(screen.getByRole("option", { name: /San Francisco/ }));
    expect(screen.getByTestId("city")).toHaveTextContent("San Francisco");
  });

  it("does not ask again for the name it has just put in the field", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    await user.click(box());
    await waitFor(() => expect(options()).toHaveLength(3));
    const before = log.calls.length;
    await user.keyboard("{ArrowDown}{Enter}");
    await new Promise((r) => setTimeout(r, 350));
    expect(log.calls.length).toBe(before);
  });

  it("the first Esc closes the list and only then does Esc reach whatever holds the field", async () => {
    const user = userEvent.setup();
    const outer = vi.fn();
    render(<div onKeyDown={(e) => e.key === "Escape" && outer()}><Harness /></div>);
    await user.click(box());
    await waitFor(() => expect(options()).toHaveLength(3));
    await user.keyboard("{Escape}");
    expect(screen.queryAllByRole("option")).toEqual([]);
    expect(outer).not.toHaveBeenCalled();
    await user.keyboard("{Escape}");
    expect(outer).toHaveBeenCalledTimes(1);
  });

  it("is just a text field when the suggestions cannot be fetched", async () => {
    server({ "/properties/facets": () => ({ status: 503, body: { error: { code: "DATABASE_UNAVAILABLE", message: "down" } } }) });
    const user = userEvent.setup();
    render(<Harness />);
    await user.type(box(), "Rome");
    await new Promise((r) => setTimeout(r, 350));
    expect(screen.getByTestId("city")).toHaveTextContent("Rome");
    expect(options()).toEqual([]);
    expect(box()).toHaveAttribute("aria-expanded", "false");
  });

  it("has no accessibility violations with the list open", async () => {
    const user = userEvent.setup();
    const { container } = render(<Harness />);
    await user.click(box());
    await waitFor(() => expect(options()).toHaveLength(3));
    await user.keyboard("{ArrowDown}");
    expect((await axe(container)).violations).toEqual([]);
  });
});

describe("in the search bars", () => {
  it("desktop: picking a suggestion fills Where and opens the dates, and Esc after the list closes the panel", async () => {
    const user = userEvent.setup();
    const onSearch = vi.fn();
    render(<SearchBar value={EMPTY} onSearch={onSearch} />);
    await user.click(screen.getByRole("button", { name: /Where/ }));
    await waitFor(() => expect(options()).toHaveLength(3));
    await user.keyboard("{ArrowDown}{Enter}");
    expect(screen.getByRole("dialog", { name: "Dates" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Where: San Jose" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Where/ }));
    await waitFor(() => expect(options().length).toBeGreaterThan(0));
    await user.keyboard("{Escape}"); // closes the list, the panel stays
    expect(screen.getByRole("dialog", { name: "Where" })).toBeInTheDocument();
    await user.keyboard("{Escape}"); // now the panel
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("phone sheet: the Where field suggests cities too and a pick fills it", async () => {
    const user = userEvent.setup();
    render(<MemoryRouter><CompactSearch value={EMPTY} onSearch={() => {}} /></MemoryRouter>);
    await user.click(screen.getByRole("button", { name: /Where to\?/ }));
    const sheet = screen.getByRole("dialog", { name: "Search stays" });
    await waitFor(() => expect(within(sheet).queryAllByRole("option")).toHaveLength(3));
    await user.click(within(sheet).getByRole("option", { name: /Santa Cruz/ }));
    expect(within(sheet).getByRole("combobox", { name: "Where" })).toHaveValue("Santa Cruz");
    await act(async () => {});
  });
});
