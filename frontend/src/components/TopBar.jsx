import { Link, useLocation } from "react-router-dom";
import { Settings } from "lucide-react";
import logoDark from "../assets/brand/diggibyte-logo-dark.png";
import logoLight from "../assets/brand/diggibyte-logo-light.png";
import ThemeToggle from "./theme/ThemeToggle";
import { useTheme } from "./theme/useTheme";
import UserAvatar from "./UserAvatar.jsx";

/**
 * Shared Diggibyte glass header: full logo (light/dark), divider, then either
 * the "Diggi Hub" title or a breadcrumb; theme switch, admin, and user on the right.
 *
 * crumbs: [{ label, to? }] — the last item is the current page.
 * leading: optional node rendered before the logo (e.g. the mobile menu button).
 */
export default function TopBar({
  user,
  children,
  onSettings,
  settingsTo,
  homeTo = "/",
  profileTo = "/profile",
  title,
  crumbs,
  leading,
}) {
  const { resolvedTheme } = useTheme();
  const location = useLocation();
  const brandLogo = resolvedTheme === "dark" ? logoDark : logoLight;
  const profileFrom = { from: location.pathname + location.search };

  return (
    <header className="topbar">
      <div className="topbar-inner">
        <div className="topbar-lockup">
          {leading}
          <Link to={homeTo} className="brand" aria-label="Diggi Hub home">
            <img src={brandLogo} alt="Diggibyte, creating value with data" className="brand-logo" width="162" height="34" />
          </Link>
          <span className="brand-divider" aria-hidden="true" />
          {crumbs?.length ? (
            <nav className="topbar-crumbs" aria-label="Breadcrumb">
              {crumbs.map((c, i) => {
                const last = i === crumbs.length - 1;
                return (
                  <span key={`${c.label}-${i}`} style={{ display: "contents" }}>
                    {i > 0 ? <span className="sep" aria-hidden="true">/</span> : null}
                    {last ? (
                      <span aria-current="page">{c.label}</span>
                    ) : c.to ? (
                      <Link to={c.to}>{c.label}</Link>
                    ) : (
                      <span>{c.label}</span>
                    )}
                  </span>
                );
              })}
            </nav>
          ) : (
            <span className="brand-name">{title || "Diggi Hub"}</span>
          )}
        </div>
        {children ? <div className="topbar-middle">{children}</div> : null}
        <div className="topbar-end">
          <ThemeToggle />
          {settingsTo ? (
            <Link to={settingsTo} className="icon-btn" aria-label="Admin" title="Admin: users and access">
              <Settings size={19} strokeWidth={1.8} aria-hidden="true" />
            </Link>
          ) : onSettings ? (
            <button className="icon-btn" onClick={onSettings} aria-label="Admin" title="Admin: users and access">
              <Settings size={19} strokeWidth={1.8} aria-hidden="true" />
            </button>
          ) : null}
          {user ? <span className="topbar-rule" aria-hidden="true" /> : null}
          {user && profileTo ? (
            <Link
              to={profileTo}
              state={profileFrom}
              className="user-chip user-chip--link"
              title={user.email ? `${user.name}, ${user.email}` : user.name}
              aria-label="Your profile"
            >
              <UserAvatar user={user} size={36} className="avatar" />
              <span className="user-meta">
                <strong>{user.name}</strong>
                <small>{user.email || user.workspace}</small>
              </span>
            </Link>
          ) : user ? (
            <div className="user-chip" title={user.email ? `${user.name}, ${user.email}` : user.name}>
              <UserAvatar user={user} size={36} className="avatar" />
              <span className="user-meta">
                <strong>{user.name}</strong>
                <small>{user.email || user.workspace}</small>
              </span>
            </div>
          ) : null}
        </div>
      </div>
    </header>
  );
}
