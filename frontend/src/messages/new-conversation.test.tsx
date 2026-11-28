import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes, useParams } from "react-router-dom";
import { beforeEach, expect, it } from "vitest";
import { AuthProvider } from "../auth/AuthContext";
import { log, ok, server } from "../test/helpers";
import { NewConversation } from "./NewConversation";
function Destination() { return <p>Opened {useParams().threadId}</p>; }
function renderPage(role: "guest" | "host") {
  sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({ token: "tok", expiresAt: Date.now() + 60000, user: { id: `${role}-1`, role } }));
  return render(<AuthProvider><MemoryRouter initialEntries={["/messages/new"]}><Routes><Route path="/messages/new" element={<NewConversation />} /><Route path="/messages/:threadId" element={<Destination />} /></Routes></MemoryRouter></AuthProvider>);
}
beforeEach(() => sessionStorage.clear());
it("lets a guest choose a listing by title and contact its host", async () => {
  server({ "/properties/search": () => ok([{ property_id: "property-one", title: "Garden studio", city: "San Jose" }]), "/properties/get": () => ok({ host_id: "host-one" }), "/threads/open": () => ok({ thread_id: "thread-one" }) });
  renderPage("guest");
  expect(await screen.findByText("Garden studio")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Message host" }));
  expect(await screen.findByText("Opened thread-one")).toBeInTheDocument();
  expect(log.calls.find(call => call.path === "/threads/open")?.body).toEqual({ participant_id: "host-one", property_id: "property-one" });
});
it("lets a host find a guest by name and open a conversation", async () => {
  server({ "/guests/search": body => ok(body.q === "Maya" ? [{ guest_id: "guest-one", first_name: "Maya", last_name: "Rao", location: "San Jose" }] : []), "/threads/open": () => ok({ thread_id: "thread-two" }) });
  renderPage("host");
  await userEvent.type(screen.getByLabelText("Guest name"), "Maya");
  await userEvent.click(screen.getByRole("button", { name: "Search" }));
  expect(await screen.findByText("Maya Rao")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Message guest" }));
  expect(await screen.findByText("Opened thread-two")).toBeInTheDocument();
  expect(log.calls.find(call => call.path === "/threads/open")?.body).toEqual({ participant_id: "guest-one" });
});
