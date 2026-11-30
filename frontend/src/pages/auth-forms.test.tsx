import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { configureAxe } from "vitest-axe";
import { AuthProvider } from "../auth/AuthContext";
import { fail, log, server, session } from "../test/helpers";
import { ToastProvider } from "../ui";
import { Login } from "./Login";
import { Register } from "./Register";

const axe = configureAxe({ rules: { region: { enabled: false } } });
function app(ui: React.ReactNode, initial = "/") {
  return render(
    <AuthProvider>
      <ToastProvider>
        <MemoryRouter initialEntries={[initial]}>
          <Routes>
            <Route path="/" element={<p>home page</p>} />
            <Route path="/host" element={<p>host landing</p>} />
            <Route path="/trips" element={<p>trips page</p>} />
            <Route path="/login" element={ui} />
            <Route path="/register/guest" element={ui} />
            <Route path="/register/host" element={ui} />
          </Routes>
        </MemoryRouter>
      </ToastProvider>
    </AuthProvider>,
  );
}

beforeEach(() => sessionStorage.clear());
const type = async (label: string, text: string) => userEvent.type(screen.getByLabelText(new RegExp(label)), text);

describe("Login", () => {
  it("signs a guest in and lands on the guest home; a host lands on the host console", async () => {
    server({ "/auth/login": (b) => session(b.role) });
    app(<Login />, "/login");
    await type("Email", "asha@example.test");
    await type("Password", "s3cret-pass");
    await userEvent.click(screen.getByRole("button", { name: "Log in" }));
    expect(await screen.findByText("home page")).toBeInTheDocument();
    expect(log.calls[0]).toEqual({ path: "/auth/login", body: { email: "asha@example.test", password: "s3cret-pass", role: "guest" } });
  });

  it("sends role=host when Host is chosen and lands on /host", async () => {
    server({ "/auth/login": (b) => session(b.role) });
    app(<Login />, "/login");
    await userEvent.click(screen.getByLabelText("Host"));
    await type("Email", "dev@example.test");
    await type("Password", "s3cret-pass");
    await userEvent.click(screen.getByRole("button", { name: "Log in" }));
    expect(await screen.findByText("host landing")).toBeInTheDocument();
    expect(log.calls[0].body.role).toBe("host");
  });

  it("checks the form before calling the server, then shows the server's message with its reference", async () => {
    server({ "/auth/login": () => fail(401, "UNAUTHENTICATED", "Email or password is incorrect") });
    app(<Login />, "/login");
    await userEvent.click(screen.getByRole("button", { name: "Log in" }));
    expect(screen.getByText("Enter a valid email address")).toBeInTheDocument();
    expect(screen.getByText("Enter your password")).toBeInTheDocument();
    expect(screen.getByLabelText(/Email/)).toHaveFocus();
    expect(log.calls).toHaveLength(0);
    await type("Email", "asha@example.test");
    await userEvent.click(screen.getByRole("button", { name: "Log in" }));
    expect(screen.getByLabelText(/Password/)).toHaveFocus();
    await type("Password", "wrong");
    await userEvent.click(screen.getByRole("button", { name: "Log in" }));
    expect(await screen.findByText("Email or password is incorrect")).toBeInTheDocument();
    expect(screen.getByText("Reference: trace-err")).toBeInTheDocument();
    expect(screen.getByLabelText(/Password/)).toHaveValue("wrong");
  });

  it("returns to the page the visitor first asked for", async () => {
    server({ "/auth/login": () => session("guest") });
    render(
      <AuthProvider>
        <MemoryRouter initialEntries={[{ pathname: "/login", state: { from: "/trips" } }]}>
          <Routes>
            <Route path="/login" element={<Login />} />
            <Route path="/trips" element={<p>trips page</p>} />
          </Routes>
        </MemoryRouter>
      </AuthProvider>,
    );
    await userEvent.type(screen.getByLabelText(/Email/), "asha@example.test");
    await userEvent.type(screen.getByLabelText(/Password/), "s3cret-pass");
    await userEvent.click(screen.getByRole("button", { name: "Log in" }));
    expect(await screen.findByText("trips page")).toBeInTheDocument();
  });
});

describe("Register", () => {
  it("registers a guest, then signs them in", async () => {
    server({ "/guests/create": () => ({ status: 201, body: { data: {} } }), "/auth/login": () => session("guest") });
    app(<Register role="guest" />, "/register/guest");
    await type("First name", "Asha");
    await type("Last name", "Rao");
    await type("Email", "asha@example.test");
    await type("Password", "s3cret-pass");
    await userEvent.click(screen.getByRole("button", { name: "Sign up" }));
    expect(await screen.findByText("home page")).toBeInTheDocument();
    expect(log.calls.map((c) => c.path)).toEqual(["/guests/create", "/auth/login"]);
    expect(log.calls[0].body).toEqual({ first_name: "Asha", last_name: "Rao", email: "asha@example.test", password: "s3cret-pass" });
  });

  it("registers a host with the single name field", async () => {
    server({ "/hosts/create": () => ({ status: 201, body: { data: {} } }), "/auth/login": () => session("host") });
    app(<Register role="host" />, "/register/host");
    await type("Name", "Dev Patel");
    await type("Email", "dev@example.test");
    await type("Password", "s3cret-pass");
    await userEvent.click(screen.getByRole("button", { name: "Sign up" }));
    expect(await screen.findByText("host landing")).toBeInTheDocument();
    expect(log.calls[0]).toEqual({ path: "/hosts/create", body: { name: "Dev Patel", email: "dev@example.test", password: "s3cret-pass" } });
  });

  it("validates before sending: required names, email format and password length, focusing the first problem", async () => {
    server({});
    app(<Register role="guest" />, "/register/guest");
    await type("Email", "nope");
    await type("Password", "short");
    await userEvent.click(screen.getByRole("button", { name: "Sign up" }));
    expect(screen.getAllByText("This field is required")).toHaveLength(2);
    expect(screen.getByText("Enter a valid email address")).toBeInTheDocument();
    expect(screen.getByText("Use at least 8 characters")).toBeInTheDocument();
    expect(log.calls).toHaveLength(0);
    expect(screen.getByLabelText(/First name/)).toHaveFocus();
  });

  it("shows a duplicate email on the email field, and maps server validation errors onto fields", async () => {
    server({ "/hosts/create": () => fail(409, "DUPLICATE_EMAIL", "exists") });
    app(<Register role="host" />, "/register/host");
    await type("Name", "Dev");
    await type("Email", "dev@example.test");
    await type("Password", "s3cret-pass");
    await userEvent.click(screen.getByRole("button", { name: "Sign up" }));
    expect(await screen.findByText(/already has an account/)).toBeInTheDocument();
    server({ "/hosts/create": () => fail(422, "VALIDATION_ERROR", "bad", { fields: [{ field: "name", message: "Too long" }] }) });
    await userEvent.click(screen.getByRole("button", { name: "Sign up" }));
    expect(await screen.findByText("Too long")).toBeInTheDocument();
  });

  it("explains a network failure instead of failing silently", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("down")));
    app(<Register role="host" />, "/register/host");
    await type("Name", "Dev");
    await type("Email", "dev@example.test");
    await type("Password", "s3cret-pass");
    await userEvent.click(screen.getByRole("button", { name: "Sign up" }));
    expect(await screen.findByText(/Cannot reach the server/)).toBeInTheDocument();
  });
});

describe("accessibility", () => {
  it.each([
    ["login", <Login />, "/login"],
    ["guest registration", <Register role="guest" />, "/register/guest"],
    ["host registration", <Register role="host" />, "/register/host"],
  ])("%s form has no axe violations, including with errors showing", async (_name, page, path) => {
    server({});
    const { container } = app(page, path);
    expect((await axe(container)).violations).toEqual([]);
    await userEvent.click(screen.getByRole("button", { name: /Log in|Sign up/ }));
    expect((await axe(container)).violations).toEqual([]);
  });
});
