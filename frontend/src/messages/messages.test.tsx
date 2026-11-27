import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, expect, it, vi } from "vitest";
import { AuthProvider } from "../auth/AuthContext";
import { fail, log, ok, server } from "../test/helpers";
import { MessagesPage } from "./MessagesPage";

const thread = { thread_id: "thread-one", participants: [{ user_id: "guest-1", role: "guest" }, { user_id: "host-1", role: "host" }], property_id: "property-one", unread_count: 0, last_message: null };
const message = { message_id: "message-one", thread_id: "thread-one", sender_id: "host-1", receiver_id: "guest-1", timestamp: "2026-11-27T18:00:00Z", message_text: "The key is at reception.", delivery_status: "READ" };
class Socket {
  static instances: Socket[] = [];
  onopen: (() => void) | null = null;
  onclose: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  constructor() { Socket.instances.push(this); }
  send() {}
  close() {}
}
function setup(routes: Parameters<typeof server>[0] = {}, path = "/messages/thread-one") {
  server({
    "/threads/byUser": () => ({ ...ok([thread]), body: { data: [thread], page: { page: 1, page_size: 20, total: 1 } } }),
    "/threads/get": () => ok(thread), "/messages/list": () => ok([message]),
    "/hosts/get": () => ok({ name: "Dev Patel" }), "/properties/get": () => ok({ title: "Garden studio", city: "San Jose" }),
    ...routes,
  });
  return render(<AuthProvider><MemoryRouter initialEntries={[path]}><Routes><Route path="/messages/:threadId?" element={<MessagesPage />} /></Routes></MemoryRouter></AuthProvider>);
}
beforeEach(() => {
  sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({ token: "tok", expiresAt: Date.now() + 60000, user: { id: "guest-1", role: "guest" } }));
  Socket.instances = [];
  vi.stubGlobal("WebSocket", Socket);
});
it("reads a named conversation and sends a persisted reply", async () => {
  setup({ "/messages/send": body => ok({ ...message, message_id: "message-two", sender_id: "guest-1", receiver_id: "host-1", message_text: body.message_text, delivery_status: "SENT" }) });
  expect(await screen.findByText(message.message_text)).toBeInTheDocument();
  expect((await screen.findAllByText("Dev Patel")).length).toBeGreaterThan(0);
  expect((await screen.findAllByText("Garden studio · San Jose")).length).toBeGreaterThan(0);
  await userEvent.type(screen.getByLabelText("Your message"), "Thanks, see you soon!");
  await userEvent.click(screen.getByRole("button", { name: "Send message" }));
  expect(await screen.findByText("Thanks, see you soon!")).toBeInTheDocument();
  expect(screen.getByLabelText("Your message")).toHaveValue("");
  expect(screen.getByText("Sent")).toBeInTheDocument();
});
it("keeps a failed draft and reuses the same message ID on retry", async () => {
  let sends = 0;
  setup({ "/messages/send": body => ++sends === 1 ? fail(503, "UNAVAILABLE", "Try again") : ok({ ...message, message_id: "message-two", sender_id: "guest-1", message_text: body.message_text }) });
  await screen.findByText(message.message_text);
  await userEvent.type(screen.getByLabelText("Your message"), "Can I check in early?");
  await userEvent.click(screen.getByRole("button", { name: "Send message" }));
  await screen.findByRole("button", { name: "Retry message" });
  expect(screen.getByLabelText("Your message")).toHaveValue("Can I check in early?");
  await userEvent.click(screen.getByRole("button", { name: "Retry message" }));
  await screen.findByText("Can I check in early?");
  const bodies = log.calls.filter(call => call.path === "/messages/send").map(call => call.body);
  expect(bodies).toHaveLength(2);
  expect(bodies[0].client_message_id).toBeTruthy();
  expect(bodies[1]).toEqual(bodies[0]);
});
it("fetches a new incoming message when the live notification arrives", async () => {
  let incoming = [message];
  setup({ "/messages/list": () => ok(incoming) });
  await screen.findByText(message.message_text);
  incoming = [...incoming, { ...message, message_id: "message-live", message_text: "Your room is ready." }];
  act(() => Socket.instances[0].onmessage?.({ data: JSON.stringify({ type: "message.new", data: { thread_id: thread.thread_id } }) }));
  expect(await screen.findByText("Your room is ready.")).toBeInTheDocument();
});
it("does not expose a composer for a forbidden thread", async () => {
  setup({ "/threads/get": () => fail(403, "NOT_A_PARTICIPANT", "You are not part of this conversation") });
  expect(await screen.findByText("You are not part of this conversation")).toBeInTheDocument();
  expect(screen.queryByLabelText("Your message")).not.toBeInTheDocument();
});
it("refreshes after the first connection opens to catch the REST-to-socket gap", async () => {
  let incoming = [message];
  setup({ "/messages/list": () => ok(incoming) });
  await screen.findByText(message.message_text);
  incoming = [...incoming, { ...message, message_id: "message-gap", message_text: "A message during connection." }];
  act(() => Socket.instances[0].onopen?.());
  expect(await screen.findByText("A message during connection.")).toBeInTheDocument();
});
it("offers an empty inbox and a useful start action", async () => {
  setup({ "/threads/byUser": () => ok([]) }, "/messages");
  expect(await screen.findByText("No conversations yet")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "New conversation" })).toHaveAttribute("href", "/messages/new");
});
it("reloads conversation history after a temporary read failure", async () => {
  let reads = 0;
  setup({ "/messages/list": () => ++reads === 1 ? fail(503, "UNAVAILABLE", "Messages are temporarily unavailable") : ok([message]) });
  await userEvent.click(await screen.findByRole("button", { name: "Reload messages" }));
  expect(await screen.findByText(message.message_text)).toBeInTheDocument();
});
it("does not display an old thread response after switching conversations", async () => {
  let finish: ((response: Response) => void) | undefined;
  setup();
  await screen.findByText(message.message_text);
  const fetch = globalThis.fetch;
  vi.stubGlobal("fetch", vi.fn((path, init) => path === "/messages/list" ? new Promise<Response>(resolve => { finish = resolve; }) : fetch(path, init)));
  await userEvent.click(screen.getByRole("button", { name: "Refresh" }));
  await userEvent.click(screen.getByRole("link", { name: "Back to messages" }));
  await act(async () => finish?.(new Response(JSON.stringify({ data: [{ ...message, message_text: "Late private reply" }] }))));
  expect(screen.queryByText("Late private reply")).not.toBeInTheDocument();
});
it("preserves the draft when a background conversation refresh fails", async () => {
  let reads = 0;
  setup({ "/threads/get": () => ++reads === 1 ? ok(thread) : fail(503, "UNAVAILABLE", "Connection interrupted") });
  await screen.findByText(message.message_text);
  await userEvent.type(screen.getByLabelText("Your message"), "Arriving around six");
  await userEvent.click(screen.getByRole("button", { name: "Refresh" }));
  await screen.findByText("Connection interrupted");
  expect(screen.getByLabelText("Your message")).toHaveValue("Arriving around six");
});
it("keeps the end of older history after a live refresh", async () => {
  let refreshed = false;
  const latest = Array.from({ length: 50 }, (_, index) => ({ ...message, message_id: `message-${index}`, timestamp: new Date(Date.UTC(2026, 10, 27, 18, 0, index)).toISOString(), message_text: `Recent note ${index}` }));
  setup({ "/messages/list": body => ok(body.before ? [{ ...message, message_id: "oldest", timestamp: "2026-11-26T18:00:00Z", message_text: "Beginning of our conversation" }] : refreshed ? [...latest.slice(0, -1), { ...latest[49], message_text: "Refreshed note" }] : latest) });
  await userEvent.click(await screen.findByRole("button", { name: "Earlier messages" }));
  await screen.findByText("Beginning of our conversation");
  expect(screen.queryByRole("button", { name: "Earlier messages" })).not.toBeInTheDocument();
  refreshed = true;
  await userEvent.click(screen.getByRole("button", { name: "Refresh" }));
  await screen.findByText("Refreshed note");
  expect(screen.queryByRole("button", { name: "Earlier messages" })).not.toBeInTheDocument();
  expect(screen.getByText("Beginning of our conversation")).toBeInTheDocument();
});
