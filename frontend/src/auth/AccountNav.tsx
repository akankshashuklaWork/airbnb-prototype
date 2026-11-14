import { Link } from "react-router-dom";
import { useAuth } from "./AuthContext";
import { LiveUpdates } from "./LiveUpdates";

const LINK = "inline-flex min-h-11 items-center rounded-md px-3 hover:bg-surface-muted";

/** Header links that depend on who is signed in, plus the live-connection badge. */
export function AccountNav() {
  const { session, logout } = useAuth();
  if (!session) {
    return (
      <>
        <li><Link className={LINK} to="/register/host">Become a host</Link></li>
        <li><Link className={LINK} to="/login">Log in</Link></li>
        <li><Link className={LINK} to="/register/guest">Sign up</Link></li>
      </>
    );
  }
  return (
    <>
      <li><LiveUpdates /></li>
      {session.user.role === "host" && <li><Link className={LINK} to="/host">Host console</Link></li>}
      <li><Link className={LINK} to="/account">Account</Link></li>
      <li><button type="button" className={LINK} onClick={logout}>Log out</button></li>
    </>
  );
}
