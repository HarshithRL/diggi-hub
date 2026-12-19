/** Set by the server (`is_admin` on /api/me). Only the admin email gets it. */
export function isAdmin(user) {
  return Boolean(user?.isAdmin);
}

export function hasModule(user, slug) {
  return (user?.modules || []).some((module) => module.slug === slug);
}

export function seesHub(user) {
  return Boolean(user?.hub) || (user?.modules?.length || 0) > 1;
}

/**
 * Where a user lands: "hub", the one module's slug, or "contact_admin".
 * Same rule as backend/profile.py `landing` (from profile.yml grants).
 */
export function landingFor(hubAccess, moduleSlugs) {
  const slugs = moduleSlugs || [];
  if (hubAccess || slugs.length > 1) return "hub";
  if (slugs.length === 1) return slugs[0];
  return "contact_admin";
}

export function landingPath(user) {
  if (user?.landingPath) return user.landingPath;
  const where = landingFor(user?.hub, (user?.modules || []).map((m) => m.slug));
  return where === "hub" || where === "contact_admin" ? "/" : `/${where}`;
}
