import { Compass, Heart, Luggage, MessageCircle, UserRound } from "lucide-react";
import { NavLink } from "react-router-dom";
import { cn } from "../lib/cn";
import { useAuth } from "./AuthContext";

const TABS = [
  { to: "/", text: "Explore", Icon: Compass }, { to: "/saved", text: "Saved", Icon: Heart },
  { to: "/trips", text: "Trips", Icon: Luggage }, { to: "/messages", text: "Messages", Icon: MessageCircle },
  { to: "/account", text: "Profile", Icon: UserRound },
];

/** Guests on phones: five tabs fixed to the bottom of the screen (ui-spec 9). Hosts use the account menu instead. */
export function BottomTabBar() {
  const { session } = useAuth();
  if (session?.user.role !== "guest") return null;
  return (
    <>
      <div className="h-20 lg:hidden" aria-hidden="true" />{/* room, so the footer is not hidden behind the bar */}
      <nav aria-label="Tabs" className="fixed inset-x-0 bottom-0 z-40 border-t border-line bg-surface pb-[env(safe-area-inset-bottom)] lg:hidden">
        <ul className="mx-auto flex max-w-xl">
          {TABS.map(({ to, text, Icon }) => (
            <li key={text} className="flex-1">
              <NavLink to={to} end={to === "/"}
                className={({ isActive }) => cn("flex min-h-16 flex-col items-center justify-center gap-0.5 text-caption font-medium", isActive ? "text-accent" : "text-ink-2")}>
                <Icon className="size-6" aria-hidden="true" />
                {text}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
    </>
  );
}
