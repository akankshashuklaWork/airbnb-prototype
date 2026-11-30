import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, expect, it } from "vitest";
import { axe } from "vitest-axe";
import { AuthProvider } from "../auth/AuthContext";
import { fail, log, ok, server } from "../test/helpers";
import { ToastProvider } from "../ui";
import { SAVED_PAGE_SIZE, SavedPage } from "./SavedPage";

const card = (n: number, over: object = {}) => ({
  property_id: `prop-${n}`, title: `Stay ${n}`, property_type: "APARTMENT", city: "San Jose", state: "CA", nightly_price: 100 + n,
  rating: 4.5, review_count: 10, status: "ACTIVE", images: [{ url: `https://img.example/${n}.jpg`, alt_text: `Photo ${n}` }], saved: true, ...over,
});
const page = (items: object[], total: number, number = 1) => ({ body: { data: items, page: { page: number, page_size: SAVED_PAGE_SIZE, total } } });
const signIn = (role: "guest" | "host") =>
  sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({ token: "tok", expiresAt: Date.now() + 60000, user: { id: `${role}-1`, role } }));
const mount = () => render(<AuthProvider><ToastProvider><MemoryRouter><SavedPage /></MemoryRouter></ToastProvider></AuthProvider>);
const calls = (path: string) => log.calls.filter(call => call.path === path);

beforeEach(() => sessionStorage.clear());

it("lists the guest's saved stays with links and photos", async () => {
  signIn("guest");
  server({ "/properties/saved": () => page([card(1), card(2, { status: "INACTIVE" })], 2) });
  mount();
  expect(await screen.findByText("Stay 1")).toBeInTheDocument();
  expect(screen.getByText("2 saved stays")).toBeInTheDocument();
  expect(calls("/properties/saved")[0].body).toEqual({ page: 1, page_size: SAVED_PAGE_SIZE });
  expect(screen.getAllByRole("link", { name: "San Jose, CA" })[0]).toHaveAttribute("href", "/property/prop-1");
  expect(screen.getByAltText("Photo 1")).toHaveAttribute("src", "https://img.example/1.jpg");
  expect(screen.getByText("Not taking bookings right now")).toBeInTheDocument();
});

it("removes a stay with an unsave request and refreshes the list", async () => {
  signIn("guest");
  let saved = [card(1), card(2)];
  server({
    "/properties/saved": () => page(saved, saved.length),
    "/properties/save": body => { saved = saved.filter(item => item.property_id !== body.property_id); return ok({ saved: false }); },
  });
  mount();
  await userEvent.click(await screen.findByRole("button", { name: "Remove Stay 1 from saved" }));
  await waitFor(() => expect(screen.queryByText("Stay 1")).not.toBeInTheDocument());
  expect(calls("/properties/save")[0].body).toEqual({ property_id: "prop-1", action: "unsave" });
  expect(screen.getByText("1 saved stay")).toBeInTheDocument();
  expect(screen.getByRole("heading", { level: 1, name: "Saved" })).toHaveFocus();
  expect(await screen.findByText("Removed from saved")).toBeInTheDocument();
});

it("keeps the stay and explains when removal fails", async () => {
  signIn("guest");
  server({ "/properties/saved": () => page([card(1)], 1), "/properties/save": () => fail(503, "DATABASE_UNAVAILABLE", "Database unavailable") });
  mount();
  await userEvent.click(await screen.findByRole("button", { name: "Remove Stay 1 from saved" }));
  expect(await screen.findByText("Could not update saved stays")).toBeInTheDocument();
  expect(screen.getByText("Stay 1")).toBeInTheDocument();
});

it("pages through saved stays and steps back when the last item of a page is removed", async () => {
  signIn("guest");
  const all = Array.from({ length: SAVED_PAGE_SIZE + 1 }, (_, index) => card(index + 1));
  server({
    "/properties/saved": body => page(all.slice((body.page - 1) * SAVED_PAGE_SIZE, body.page * SAVED_PAGE_SIZE), all.length, body.page),
    "/properties/save": body => { all.splice(all.findIndex(item => item.property_id === body.property_id), 1); return ok({ saved: false }); },
  });
  mount();
  await screen.findByText("Stay 1");
  expect(screen.getByText("Page 1 of 2")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Next" }));
  expect(await screen.findByText(`Stay ${SAVED_PAGE_SIZE + 1}`)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: `Remove Stay ${SAVED_PAGE_SIZE + 1} from saved` }));
  expect(await screen.findByText("Stay 1")).toBeInTheDocument();
  expect(screen.queryByRole("navigation", { name: "Pagination" })).not.toBeInTheDocument();
  expect(calls("/properties/saved").map(call => call.body.page)).toEqual([1, 2, 2, 1]);
});

it("shows an empty state with a way back to search", async () => {
  signIn("guest");
  server({ "/properties/saved": () => page([], 0) });
  mount();
  const empty = await screen.findByText("No saved stays yet");
  expect(within(empty.closest("section") as HTMLElement).getByRole("link", { name: "Explore stays" })).toHaveAttribute("href", "/");
});

it("shows an error with retry", async () => {
  signIn("guest");
  server({ "/properties/saved": () => fail(503, "DATABASE_UNAVAILABLE", "Database unavailable") });
  mount();
  expect(await screen.findByText("Database unavailable")).toBeInTheDocument();
  server({ "/properties/saved": () => page([card(1)], 1) });
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByText("Stay 1")).toBeInTheDocument();
});

it("tells hosts that saving is for guest accounts and calls nothing", async () => {
  signIn("host");
  server({});
  mount();
  expect(await screen.findByRole("heading", { level: 2, name: "Saved stays are for guest accounts" })).toBeInTheDocument();
  expect(log.calls).toEqual([]);
});

it("has no accessibility violations", async () => {
  signIn("guest");
  server({ "/properties/saved": () => page([card(1), card(2)], 2) });
  const { container } = mount();
  await screen.findByText("Stay 1");
  expect((await axe(container)).violations).toEqual([]);
});

it("restores focus when the last saved stay is removed", async () => {
  signIn("guest");
  let saved = [card(1)];
  server({
    "/properties/saved": () => page(saved, saved.length),
    "/properties/save": () => { saved = []; return ok({ saved: false }); },
  });
  mount();
  await userEvent.click(await screen.findByRole("button", { name: "Remove Stay 1 from saved" }));
  await screen.findByText("No saved stays yet");
  expect(screen.getByRole("heading", { level: 1, name: "Saved" })).toHaveFocus();
});

it("does not steal focus moved outside the list while removal is pending", async () => {
  signIn("guest");
  let finish!: (value: ReturnType<typeof ok>) => void;
  let saved = [card(1)];
  server({
    "/properties/saved": () => page(saved, saved.length),
    "/properties/save": () => new Promise(resolve => { finish = resolve; }),
  });
  render(<><button>Other control</button><AuthProvider><ToastProvider><MemoryRouter><SavedPage /></MemoryRouter></ToastProvider></AuthProvider></>);
  await userEvent.click(await screen.findByRole("button", { name: "Remove Stay 1 from saved" }));
  await userEvent.click(screen.getByRole("button", { name: "Other control" }));
  saved = [];
  await act(async () => finish(ok({ saved: false })));
  await screen.findByText("No saved stays yet");
  expect(screen.getByRole("button", { name: "Other control" })).toHaveFocus();
});
