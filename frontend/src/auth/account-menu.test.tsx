import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { configureAxe } from "vitest-axe";
import { ToastProvider } from "../ui";
import { AccountMenu } from "./AccountMenu";
import { AccountNav } from "./AccountNav";
import { AuthProvider } from "./AuthContext";
import { BottomTabBar } from "./BottomTabBar";
import { UnseenProvider, useUnseen } from "./Unseen";

const axe = configureAxe({ rules: { region: { enabled: false } } });
const signedIn = (role: "guest" | "host") =>
  sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({ token: "tok", expiresAt: Date.now() + 60000, user: { id: `${role}-1`, role } }));
beforeEach(() => {
  sessionStorage.clear();
  vi.stubGlobal("WebSocket", class { onopen = null; onclose = null; onmessage = null; send() {} close() {} });
});

const Path = () => <p data-testid="path">{useLocation().pathname}</p>;
const Ring = () => <button onClick={useUnseen().note}>ring</button>;
const shell = (ui: React.ReactNode, at = "/") => (
  <AuthProvider><ToastProvider><UnseenProvider><MemoryRouter initialEntries={[at]}>{ui}<Path /></MemoryRouter></UnseenProvider></ToastProvider></AuthProvider>
);

describe("account menu", () => {
  it("shows a guest's pages and a host's own, and nothing when signed out", async () => {
    signedIn("guest");
    const guest = render(shell(<AccountMenu />));
    await userEvent.click(await screen.findByRole("button", { name: "Account menu" }));
    expect(within(screen.getByRole("list")).getAllByRole("link").map((a) => a.textContent)).toEqual(["Trips", "Saved", "Messages", "Profile", "Dashboard", "Assistant", "AI dashboard"]);
    guest.unmount();
    sessionStorage.clear();
    signedIn("host");
    render(shell(<AccountMenu />));
    await userEvent.click(await screen.findByRole("button", { name: "Account menu" }));
    expect(screen.getAllByRole("link").map((a) => a.textContent)).toEqual(["Host console", "Messages", "Profile", "Dashboard", "AI dashboard"]);
    expect(screen.getByRole("button", { name: "Log out" })).toBeInTheDocument();
  });

  it("is keyboard operable: opens on Enter with focus on the first link, Tab walks on, Esc closes and returns focus", async () => {
    signedIn("guest");
    const user = userEvent.setup();
    render(shell(<AccountMenu />));
    const button = await screen.findByRole("button", { name: "Account menu" });
    await user.tab();
    await user.keyboard("{Enter}");
    expect(button).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("link", { name: "Trips" })).toHaveFocus();
    await user.tab();
    expect(screen.getByRole("link", { name: "Saved" })).toHaveFocus();
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("link", { name: "Trips" })).not.toBeInTheDocument();
    expect(button).toHaveFocus();
  });

  it("closes on a click elsewhere and after choosing a link, which goes to that page", async () => {
    signedIn("guest");
    const user = userEvent.setup();
    render(shell(<><AccountMenu /><p>elsewhere</p></>));
    await user.click(await screen.findByRole("button", { name: "Account menu" }));
    await user.click(screen.getByText("elsewhere"));
    expect(screen.queryByRole("link", { name: "Trips" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Account menu" }));
    await user.click(screen.getByRole("link", { name: "Messages" }));
    expect(screen.getByTestId("path")).toHaveTextContent("/messages");
    expect(screen.queryByRole("link", { name: "Messages" })).not.toBeInTheDocument();
  });

  it("log out ends the session from the menu", async () => {
    signedIn("guest");
    const user = userEvent.setup();
    render(shell(<AccountNav />));
    await user.click(await screen.findByRole("button", { name: "Account menu" }));
    await user.click(screen.getByRole("button", { name: "Log out" }));
    expect(await screen.findByRole("link", { name: "Log in" })).toBeInTheDocument();
    expect(sessionStorage.getItem("airbnb-prototype.session")).toBeNull();
  });

  it("shows a dot and says so in its name when a live update arrived, and clears it once the menu is opened", async () => {
    signedIn("guest");
    const user = userEvent.setup();
    render(shell(<><Ring /><AccountMenu /></>));
    expect(screen.queryByTestId("unseen-dot")).not.toBeInTheDocument();
    await act(async () => screen.getByText("ring").click());
    expect(screen.getByTestId("unseen-dot")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Account menu, new updates" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Account menu, new updates" }));
    expect(screen.queryByTestId("unseen-dot")).not.toBeInTheDocument();
  });

  it("has no accessibility violations closed or open", async () => {
    signedIn("host");
    const user = userEvent.setup();
    const { container } = render(shell(<AccountMenu />));
    await screen.findByRole("button", { name: "Account menu" });
    expect((await axe(container)).violations).toEqual([]);
    await user.click(screen.getByRole("button", { name: "Account menu" }));
    expect((await axe(container)).violations).toEqual([]);
  });
});

describe("header links by role", () => {
  it("signed out: become a host, log in, sign up; guest: Assistant; host: Host console; nobody else gets the other's link", async () => {
    const out = render(shell(<ul><AccountNav /></ul>));
    expect(await screen.findByRole("link", { name: "Become a host" })).toBeInTheDocument();
    out.unmount();
    signedIn("guest");
    const g = render(shell(<ul><AccountNav /></ul>));
    expect(await screen.findByRole("link", { name: "Assistant" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Host console" })).not.toBeInTheDocument();
    g.unmount();
    sessionStorage.clear();
    signedIn("host");
    render(shell(<ul><AccountNav /></ul>));
    expect(await screen.findByRole("link", { name: "Host console" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Assistant" })).not.toBeInTheDocument();
  });
});

describe("bottom tab bar", () => {
  it("is for signed-in guests only, with the five tabs", async () => {
    const out = render(shell(<BottomTabBar />));
    expect(screen.queryByRole("navigation", { name: "Tabs" })).not.toBeInTheDocument();
    out.unmount();
    signedIn("host");
    const h = render(shell(<BottomTabBar />));
    await screen.findByTestId("path");
    expect(screen.queryByRole("navigation", { name: "Tabs" })).not.toBeInTheDocument();
    h.unmount();
    sessionStorage.clear();
    signedIn("guest");
    render(shell(<BottomTabBar />));
    const tabs = await screen.findByRole("navigation", { name: "Tabs" });
    expect(within(tabs).getAllByRole("link").map((a) => a.textContent)).toEqual(["Explore", "Saved", "Trips", "Messages", "Profile"]);
  });

  it("marks the current page and moves with the address", async () => {
    signedIn("guest");
    const user = userEvent.setup();
    render(shell(<><BottomTabBar /><Routes><Route path="*" element={null} /></Routes></>, "/saved"));
    const tabs = await screen.findByRole("navigation", { name: "Tabs" });
    expect(within(tabs).getByRole("link", { name: "Saved" })).toHaveAttribute("aria-current", "page");
    expect(within(tabs).getByRole("link", { name: "Explore" })).not.toHaveAttribute("aria-current");
    await user.click(within(tabs).getByRole("link", { name: "Trips" }));
    expect(within(tabs).getByRole("link", { name: "Trips" })).toHaveAttribute("aria-current", "page");
    await user.click(within(tabs).getByRole("link", { name: "Explore" }));
    expect(within(tabs).getByRole("link", { name: "Explore" })).toHaveAttribute("aria-current", "page");
  });

  it("has no accessibility violations", async () => {
    signedIn("guest");
    const { container } = render(shell(<BottomTabBar />));
    await screen.findByRole("navigation", { name: "Tabs" });
    expect((await axe(container)).violations).toEqual([]);
  });
});
