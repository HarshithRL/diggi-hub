import { useEffect, useState } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { ChevronsUpDown, Menu, MessageCircle, Search, Settings } from "lucide-react";
import { useUser } from "../../context/index.js";
import TopBar from "../TopBar.jsx";
import ModuleIcon from "../ModuleIcon.jsx";
import { isAdmin, seesHub } from "../../lib/access.js";
import "../../styles/module-shell.css";

/**
 * Shared module chrome: Diggibyte glass header with an "Diggi Hub / <module>"
 * breadcrumb, then a glass sidebar (module card, search, nav, admin) + main content.
 * Conversation history lives in the chat right panel.
 */
export default function PageShell({
  moduleId,
  title,
  basePath,
  chatPath,
  navLinks,
  children,
  isChat = false,
  isDashboard = false,
  hideRail = false,
  railSlot = null,
  onSearchClick = null,
}) {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const { user } = useUser();
  const [railOpen, setRailOpen] = useState(false);

  const chatActive = chatPath ? pathname.startsWith(chatPath) : false;
  const hubAccess = seesHub(user);
  const homeTo = hubAccess ? "/" : basePath;
  const chatTo = chatActive ? pathname : chatPath;
  const links = navLinks || [
    { to: chatPath, label: "Assistant", icon: MessageCircle, match: "chat" },
  ];

  useEffect(() => {
    function onKey(event) {
      if (!(event.metaKey || event.ctrlKey) || event.key.toLowerCase() !== "k") return;
      event.preventDefault();
      if (onSearchClick) onSearchClick();
      else if (chatPath) navigate(chatPath);
      setRailOpen(false);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [navigate, chatPath, onSearchClick]);

  function handleSearch() {
    if (onSearchClick) onSearchClick();
    else if (chatPath) navigate(chatPath);
    closeRail();
  }

  function closeRail() {
    setRailOpen(false);
  }

  function isActive(match) {
    if (match === "chat") return chatActive;
    if (match === "dashboard") {
      return pathname === basePath || pathname === `${basePath}/`;
    }
    return pathname.startsWith(`${basePath}/${match}`);
  }

  const moduleCard = (
    <>
      <ModuleIcon moduleId={moduleId} size={36} />
      <span className="module-rail-module-text">
        <span>Diggibyte AI module</span>
        <span>{title}</span>
      </span>
      {hubAccess ? (
        <ChevronsUpDown className="module-rail-swap" size={16} strokeWidth={1.75} aria-hidden="true" />
      ) : null}
    </>
  );

  return (
    <div className={"page module-shell" + (railOpen ? " rail-open" : "")}>
      <TopBar
        user={user}
        homeTo={homeTo}
        crumbs={[{ label: "Diggi Hub", to: hubAccess ? "/" : undefined }, { label: title }]}
        leading={
          <button
            type="button"
            className="icon-btn only-mobile module-menu-btn"
            onClick={() => setRailOpen((v) => !v)}
            aria-label={`Open ${title} menu`}
            aria-expanded={railOpen}
          >
            <Menu size={18} strokeWidth={2} aria-hidden="true" />
          </button>
        }
      />

      <div className={"module-shell-grid" + (hideRail ? " is-rail-hidden" : "")}>
        {hideRail ? null : (
          <aside className="module-rail" aria-label={`${title} navigation`}>
          {hubAccess ? (
            <Link
              to="/"
              className="module-rail-module"
              onClick={closeRail}
              aria-label={`Switch module, current: ${title}`}
            >
              {moduleCard}
            </Link>
          ) : (
            <div className="module-rail-module">{moduleCard}</div>
          )}

          {railSlot ? <div className="module-rail-slot">{railSlot}</div> : null}

          <button type="button" className="module-rail-search" onClick={handleSearch}>
            <Search size={16} strokeWidth={1.75} aria-hidden="true" />
            <span>{onSearchClick ? "Ask assistant" : "Search"}</span>
            <kbd>⌘K</kbd>
          </button>

          <nav aria-label={`${title} module`}>
            <ul className="module-rail-nav">
              {links.map((item) => {
                const Icon = item.icon;
                const to = item.match === "chat" ? chatTo : item.to;
                return (
                  <li key={item.match}>
                    <NavLink
                      to={to}
                      end={item.match === "dashboard"}
                      onClick={closeRail}
                      className={() => (isActive(item.match) ? "is-active" : "")}
                      aria-current={isActive(item.match) ? "page" : undefined}
                    >
                      <span className="module-rail-icon">
                        <Icon size={18} strokeWidth={1.75} aria-hidden="true" />
                      </span>
                      <span className="module-rail-label">{item.label}</span>
                      {item.badge > 0 ? (
                        <span className="module-rail-badge" aria-label={`${item.badge} pending`}>
                          {item.badge}
                        </span>
                      ) : null}
                    </NavLink>
                  </li>
                );
              })}
            </ul>
          </nav>

          <div className="module-rail-spacer" />

          {isAdmin(user) ? (
            <nav className="module-rail-section module-rail-system" aria-label="Administration">
              <Link to="/admin" className="module-rail-settings" onClick={closeRail}>
                <Settings size={16} strokeWidth={1.75} aria-hidden="true" />
                Admin
              </Link>
            </nav>
          ) : null}
        </aside>
        )}

        <div className={"module-main" + (isChat ? " is-chat" : "") + (isDashboard ? " is-dashboard" : "")}>
          {children}
        </div>
      </div>
    </div>
  );
}
