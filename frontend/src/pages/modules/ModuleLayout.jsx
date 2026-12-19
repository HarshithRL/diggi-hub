import { Outlet, useLocation } from "react-router-dom";
import PageShell from "../../components/layout/PageShell.jsx";

/**
 * Optional wrapper that mounts the shared module sidebar around nested routes.
 * Pass module config via React Router route handle / parent props.
 */
export default function ModuleLayout({
  moduleId,
  title,
  railLabel,
  basePath,
  chatPath,
  navLinks,
  /** When true, every non-chat route uses full-bleed dashboard chrome. */
  allPagesDashboard = false,
  hideRail = false,
}) {
  const { pathname } = useLocation();
  const isChat = pathname.startsWith(chatPath);
  const isDashboard =
    allPagesDashboard
      ? !isChat
      : pathname === basePath || pathname === `${basePath}/`;

  return (
    <PageShell
      moduleId={moduleId}
      title={title}
      railLabel={railLabel}
      basePath={basePath}
      chatPath={chatPath}
      navLinks={navLinks}
      isChat={isChat}
      isDashboard={isDashboard}
      hideRail={hideRail}
    >
      <Outlet />
    </PageShell>
  );
}
