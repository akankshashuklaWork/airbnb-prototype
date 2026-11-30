import { UserRound } from "lucide-react";
import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { Link } from "react-router-dom";
import { cn } from "../lib/cn";
import { useAuth } from "./AuthContext";
import { useUnseen } from "./Unseen";

const ROW = "flex min-h-11 w-full items-center rounded-md px-3 text-left text-small hover:bg-surface-muted";
// `phoneOnly` items are links the header shows by itself from the sm breakpoint up
const GUEST = [
  { to: "/trips", text: "Trips" }, { to: "/saved", text: "Saved" }, { to: "/messages", text: "Messages" },
  { to: "/account", text: "Profile" }, { to: "/dashboard", text: "Dashboard" }, { to: "/ops/platform", text: "Operations" }, { to: "/assistant", text: "Assistant", phoneOnly: true },
];
const HOST = [
  { to: "/host", text: "Host console", phoneOnly: true }, { to: "/messages", text: "Messages" },
  { to: "/account", text: "Profile" }, { to: "/host", text: "Dashboard" }, { to: "/ops/platform", text: "Operations" },
];

/** Avatar button with a menu of the signed-in user's pages (ui-spec 9). A dot on the button says a live update arrived.
 *  Plain disclosure: Tab walks the links, Esc closes and returns focus, a click elsewhere closes. */
export function AccountMenu() {
  const { session, logout } = useAuth();
  const { unseen, markSeen } = useUnseen();
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    markSeen();
    root.current?.querySelector<HTMLElement>("a, button[data-item]")?.focus();
    const away = (e: MouseEvent) => !root.current?.contains(e.target as Node) && setOpen(false);
    document.addEventListener("mousedown", away);
    return () => document.removeEventListener("mousedown", away);
  }, [open, markSeen]);

  if (!session) return null;
  const items = session.user.role === "host" ? HOST : GUEST;
  const onKey = (e: KeyboardEvent) => {
    if (e.key === "Escape" && open) (e.stopPropagation(), setOpen(false), button.current?.focus());
  };
  return (
    <div ref={root} className="relative" onKeyDown={onKey}>
      <button ref={button} type="button" aria-expanded={open} aria-controls="account-menu"
        aria-label={unseen ? "Account menu, new updates" : "Account menu"} onClick={() => setOpen(!open)}
        className="relative inline-flex size-11 items-center justify-center rounded-full border border-line-input bg-surface hover:bg-surface-muted">
        <UserRound className="size-5" aria-hidden="true" />
        {unseen && <span data-testid="unseen-dot" aria-hidden="true" className="absolute right-0 top-0 size-3 rounded-full bg-danger ring-2 ring-surface" />}
      </button>
      {open && (
        <div id="account-menu" className="absolute right-0 top-full z-50 mt-2 w-56 rounded-xl border border-line bg-surface p-2 shadow-lg">
          <ul>
            {items.map((i) => (
              <li key={i.text} className={cn(i.phoneOnly && "sm:hidden")}>
                <Link to={i.to} className={ROW} onClick={() => setOpen(false)}>{i.text}</Link>
              </li>
            ))}
            <li className="mt-1 border-t border-line pt-1">
              <button type="button" data-item className={ROW} onClick={() => (setOpen(false), logout())}>Log out</button>
            </li>
          </ul>
        </div>
      )}
    </div>
  );
}
