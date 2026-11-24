import { Link } from "react-router-dom";
import { AccountMenu } from "./AccountMenu";
import { useAuth } from "./AuthContext";
import { LiveUpdates } from "./LiveUpdates";

const LINK = "inline-flex min-h-11 items-center whitespace-nowrap rounded-md px-2 hover:bg-surface-muted sm:px-3";

/** The header's right side: sign-in links when signed out; when signed in the live badge, the role's own link and the
 *  account menu. On phones the extra links live in the menu so the header stays on one row. */
export function AccountNav() {
  const { session } = useAuth();
  if (!session) {
    return (
      <>
        <li className="hidden sm:block"><Link className={LINK} to="/register/host">Become a host</Link></li>
        <li><Link className={LINK} to="/login">Log in</Link></li>
        <li><Link className={LINK} to="/register/guest">Sign up</Link></li>
      </>
    );
  }
  return (
    <>
      <li><LiveUpdates /></li>
      {session.user.role === "host" ? (
        <li className="hidden sm:block"><Link className={LINK} to="/host">Host console</Link></li>
      ) : (
        <li className="hidden sm:block"><Link className={LINK} to="/assistant">Assistant</Link></li>
      )}
      <li><AccountMenu /></li>
    </>
  );
}
