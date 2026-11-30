import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, expect, it } from "vitest";
import { axe } from "vitest-axe";
import { AuthProvider } from "../auth/AuthContext";
import { fail, log, ok, server } from "../test/helpers";
import { Account, validateProfile } from "./Account";

const guest = {
  guest_id: "guest-1", first_name: "Asha", last_name: "Rao", email: "asha@example.test", phone: null, location: "San Jose, CA",
  profile_photo_url: null, preferences: { amenities: ["kitchen"], max_price: 250, pets: true }, saved_properties_count: 3,
  booking_count: 2, profile_created_datetime: "2026-11-14T00:00:00Z",
};
const host = { host_id: "host-1", name: "Dev Patel", email: "dev@example.test", phone: "+14085550100", profile_photo_url: null, host_since: "2026-11-14", verification_status: "UNVERIFIED" };
const signIn = (role: "guest" | "host") =>
  sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({ token: "tok", expiresAt: Date.now() + 60000, user: { id: `${role}-1`, role } }));
const mount = () => render(<AuthProvider><MemoryRouter initialEntries={["/account"]}><Routes>
  <Route path="/account" element={<Account />} />
  <Route path="/" element={<p>Home page</p>} />
</Routes></MemoryRouter></AuthProvider>);
const calls = (path: string) => log.calls.filter(call => call.path === path);
const retype = async (label: string, value: string) => {
  const input = screen.getByLabelText(label);
  await userEvent.clear(input);
  if (value) await userEvent.type(input, value);
};

beforeEach(() => sessionStorage.clear());

it("preserves focus outside the editor when a delayed save completes", async () => {
  signIn("guest");
  let finish!: () => void;
  const pending = new Promise<void>(resolve => { finish = resolve; });
  server({ "/guests/get": () => ok(guest), "/guests/update": async body => {
    await pending;
    return ok({ ...guest, ...body });
  } });
  mount();
  await userEvent.click(await screen.findByRole("button", { name: "Edit profile" }));
  await retype("First name *", "Asha K");
  await userEvent.click(screen.getByRole("button", { name: "Save profile" }));
  for (let i = 0; i < 30 && document.activeElement !== screen.getByRole("button", { name: "Log out" }); i++) await userEvent.tab();
  expect(screen.getByRole("button", { name: "Log out" })).toHaveFocus();
  await act(async () => finish());
  await screen.findByText("Your profile was saved.");
  expect(screen.getByRole("button", { name: "Log out" })).toHaveFocus();
});

it("shows the guest attributes from the profile", async () => {
  signIn("guest");
  server({ "/guests/get": () => ok(guest) });
  mount();
  expect(await screen.findByText("Asha Rao")).toBeInTheDocument();
  expect(screen.getByText("San Jose, CA")).toBeInTheDocument();
  expect(screen.getByText("Kitchen")).toBeInTheDocument();
  expect(screen.getByText("Not set")).toBeInTheDocument();
  expect(screen.getByText("2")).toBeInTheDocument();
  expect(screen.getByText("3")).toBeInTheDocument();
});

it("updates only the changed guest fields and keeps unknown preferences", async () => {
  signIn("guest");
  server({
    "/guests/get": () => ok(guest),
    "/guests/update": body => ok({ ...guest, ...body }),
  });
  mount();
  await userEvent.click(await screen.findByRole("button", { name: "Edit profile" }));
  expect(screen.getByLabelText(/^Email/)).toBeDisabled();
  await retype("First name *", "Asha K");
  await retype("Phone", "+1 408 555 0100");
  await userEvent.click(screen.getByLabelText("Parking"));
  await retype("Usual maximum price per night (USD)", "199.5");
  await userEvent.click(screen.getByRole("button", { name: "Save profile" }));
  await waitFor(() => expect(calls("/guests/update")).toHaveLength(1));
  expect(calls("/guests/update")[0].body).toEqual({
    guest_id: "guest-1", first_name: "Asha K", phone: "+1 408 555 0100",
    preferences: { amenities: ["kitchen", "parking"], max_price: 199.5, pets: true },
  });
  expect(await screen.findByText("Your profile was saved.")).toBeInTheDocument();
  expect(screen.getByText("Asha K Rao")).toBeInTheDocument();
});

it("clears optional fields with null and removes emptied preferences", async () => {
  signIn("guest");
  server({ "/guests/get": () => ok({ ...guest, preferences: { amenities: ["kitchen"] } }), "/guests/update": body => ok({ ...guest, ...body }) });
  mount();
  await userEvent.click(await screen.findByRole("button", { name: "Edit profile" }));
  await retype("Location", "");
  await userEvent.click(screen.getByLabelText("Kitchen"));
  await userEvent.click(screen.getByRole("button", { name: "Save profile" }));
  await waitFor(() => expect(calls("/guests/update")).toHaveLength(1));
  expect(calls("/guests/update")[0].body).toEqual({ guest_id: "guest-1", location: null, preferences: null });
});

it("saves nothing when nothing changed and validates before sending", async () => {
  signIn("guest");
  server({ "/guests/get": () => ok(guest) });
  mount();
  await userEvent.click(await screen.findByRole("button", { name: "Edit profile" }));
  await userEvent.click(screen.getByRole("button", { name: "Save profile" }));
  expect(await screen.findByRole("button", { name: "Edit profile" })).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Edit profile" }));
  await retype("First name *", "");
  await retype("Phone", "abc");
  await userEvent.click(screen.getByRole("button", { name: "Save profile" }));
  expect(screen.getByText("This field is required.")).toBeInTheDocument();
  expect(screen.getByText("Use 7 to 20 digits, spaces or + - ( ).")).toBeInTheDocument();
  expect(calls("/guests/update")).toHaveLength(0);
  expect(screen.getByLabelText("First name *")).toHaveFocus();
});

it("keeps the form and shows the server message when saving fails", async () => {
  signIn("guest");
  server({ "/guests/get": () => ok(guest), "/guests/update": () => fail(422, "VALIDATION_ERROR", "phone: invalid") });
  mount();
  await userEvent.click(await screen.findByRole("button", { name: "Edit profile" }));
  await retype("Last name *", "Rao-Singh");
  await userEvent.click(screen.getByRole("button", { name: "Save profile" }));
  expect(await screen.findByText("phone: invalid")).toBeInTheDocument();
  expect(screen.getByRole("form", { name: "Edit profile" })).toBeInTheDocument();
});

it("lets a host edit name and phone but offers no account deletion", async () => {
  signIn("host");
  server({ "/hosts/get": () => ok(host), "/hosts/update": body => ok({ ...host, ...body }) });
  mount();
  await userEvent.click(await screen.findByRole("button", { name: "Edit profile" }));
  expect(screen.queryByLabelText("Location")).not.toBeInTheDocument();
  await retype("Name *", "Dev P. Patel");
  await retype("Phone", "");
  await userEvent.click(screen.getByRole("button", { name: "Save profile" }));
  await waitFor(() => expect(calls("/hosts/update")).toHaveLength(1));
  expect(calls("/hosts/update")[0].body).toEqual({ host_id: "host-1", name: "Dev P. Patel", phone: null });
  expect(await screen.findByText("Dev P. Patel")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Delete account" })).not.toBeInTheDocument();
});

it("deletes a guest account only after confirmation, then signs out and goes home", async () => {
  signIn("guest");
  server({ "/guests/get": () => ok(guest), "/guests/delete": () => ok({ deleted: true }) });
  mount();
  await userEvent.click(await screen.findByRole("button", { name: "Delete account" }));
  expect(screen.getByRole("button", { name: "Keep my account" })).toHaveFocus();
  await userEvent.click(screen.getByRole("button", { name: "Keep my account" }));
  expect(screen.getByRole("button", { name: "Delete account" })).toHaveFocus();
  expect(calls("/guests/delete")).toHaveLength(0);
  await userEvent.click(screen.getByRole("button", { name: "Delete account" }));
  await userEvent.click(screen.getByRole("button", { name: "Yes, delete my account" }));
  expect(await screen.findByText("Home page")).toBeInTheDocument();
  expect(calls("/guests/delete")[0].body).toEqual({ guest_id: "guest-1" });
  expect(sessionStorage.getItem("airbnb-prototype.session")).toBeNull();
});

it("stays signed in and explains when deletion fails", async () => {
  signIn("guest");
  server({ "/guests/get": () => ok(guest), "/guests/delete": () => fail(503, "DATABASE_UNAVAILABLE", "Database unavailable") });
  mount();
  await userEvent.click(await screen.findByRole("button", { name: "Delete account" }));
  await userEvent.click(screen.getByRole("button", { name: "Yes, delete my account" }));
  expect(await screen.findByText("Database unavailable")).toBeInTheDocument();
  expect(sessionStorage.getItem("airbnb-prototype.session")).not.toBeNull();
});

it("validates the profile rules of each role", () => {
  const base = { first_name: "A", last_name: "B", name: "", phone: "", location: "", profile_photo_url: "", amenities: [], max_price: "" };
  expect(validateProfile(base, "guest")).toEqual({});
  expect(validateProfile({ ...base, max_price: "0" }, "guest").max_price).toBe("Enter an amount from 1 to 10000.");
  expect(validateProfile({ ...base, max_price: "12.345" }, "guest").max_price).toBe("Enter an amount from 1 to 10000.");
  expect(validateProfile({ ...base, location: "x".repeat(121) }, "guest").location).toBe("Use at most 120 characters.");
  expect(validateProfile(base, "host").name).toBe("This field is required.");
  expect(validateProfile({ ...base, name: "H" }, "host")).toEqual({});
});

it("has no accessibility violations in view and edit modes", async () => {
  signIn("guest");
  server({ "/guests/get": () => ok(guest) });
  const { container } = mount();
  await screen.findByText("Asha Rao");
  expect((await axe(container)).violations).toEqual([]);
  await userEvent.click(screen.getByRole("button", { name: "Edit profile" }));
  expect((await axe(container)).violations).toEqual([]);
});
