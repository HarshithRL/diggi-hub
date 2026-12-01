import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, getLastRequestId } from "../api/index.js";
import { log } from "../lib/log.js";

const UserContext = createContext(null);

const EMPTY_ACCESS = {
  persona: "",
  status: "",
  hub: false,
  contactAdmin: false,
  isAdmin: false,
  landingPath: "/",
  preferredMode: "light",
  preferredModel: "haiku",
  databricksConnector: false,
  hasProfileImage: false,
  profileImageUrl: null,
  modules: [],
};
const LOADING_USER = { name: "…", givenName: "", initials: "…", email: "", ...EMPTY_ACCESS };
const UNKNOWN_USER = { name: "Unknown user", givenName: "", initials: "?", email: "", ...EMPTY_ACCESS };
const SIGN_IN_FAILED = { name: "Not signed in", givenName: "", initials: "?", email: "", ...EMPTY_ACCESS };

let mePromise;

function fetchMe({ force = false } = {}) {
  if (force) mePromise = null;
  if (!mePromise) mePromise = api.me();
  return mePromise;
}

function displayName(payload) {
  const fromApi = (payload.display_name || "").trim();
  if (fromApi && !fromApi.includes("@")) return fromApi;
  const preferred = (payload.preferred_username || "").trim();
  if (preferred && !preferred.includes("@")) return preferred;
  const email = (payload.email || "").trim();
  const at = email.indexOf("@");
  const local = at > 0 ? email.slice(0, at) : email;
  const readable = local.replace(/[._-]+/g, " ").trim();
  if (!readable) return UNKNOWN_USER.name;
  return readable.replace(/\b\w/g, (c) => c.toUpperCase());
}

function givenName(payload, name) {
  const fromApi = (payload.given_name || "").trim();
  if (fromApi && !fromApi.includes("@")) return fromApi;
  return name.split(/\s+/)[0] || "";
}

function initialsFrom(name) {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase();
  const token = parts[0] || "?";
  return token.slice(0, 2).toUpperCase();
}

function userFromPayload(payload) {
  const name = displayName(payload);
  const apiInitials = (payload.initials || "").trim();
  return {
    name,
    givenName: givenName(payload, name),
    initials: apiInitials || initialsFrom(name),
    email: (payload.email || "").trim(),
    persona: payload.persona || "",
    status: payload.status || "",
    hub: Boolean(payload.hub),
    contactAdmin: Boolean(payload.contact_admin),
    isAdmin: Boolean(payload.is_admin),
    landingPath: payload.landing_path || "/",
    preferredMode: payload.preferred_mode || "light",
    preferredModel: payload.preferred_model || "haiku",
    databricksConnector: Boolean(payload.databricks_connector),
    hasProfileImage: Boolean(payload.has_profile_image),
    profileImageUrl: payload.has_profile_image
      ? `${payload.profile_image_url || "/api/me/avatar"}?t=${Date.now()}`
      : null,
    modules: Array.isArray(payload.modules) ? payload.modules : [],
  };
}

export function UserProvider({ children }) {
  const [status, setStatus] = useState("loading");
  const [user, setUser] = useState(LOADING_USER);
  const [authError, setAuthError] = useState("");

  useEffect(() => {
    fetchMe()
      .then((payload) => {
        setUser(userFromPayload(payload));
        setAuthError("");
        setStatus("success");
        const requestId = payload.request_id || getLastRequestId();
        if (requestId) {
          log.info("auth_ready", "Hub identity loaded", { requestId, op: "GET /me" });
        }
      })
      .catch((err) => {
        log.error("me_load_failed", err, { requestId: getLastRequestId() || undefined, op: "GET /me" });
        setUser(SIGN_IN_FAILED);
        setAuthError(err?.message || "Could not load the signed-in user.");
        setStatus("error");
      });
  }, []);

  const updatePreferences = useCallback(async (patch) => {
    const body = {};
    if (patch.preferred_mode != null || patch.preferredMode != null) {
      body.preferred_mode = patch.preferred_mode || patch.preferredMode;
    }
    if (patch.preferred_model != null || patch.preferredModel != null) {
      body.preferred_model = patch.preferred_model || patch.preferredModel;
    }
    const saved = await api.updatePreferences(body);
    setUser((current) => ({
      ...current,
      preferredMode: saved.preferred_mode || current.preferredMode,
      preferredModel: saved.preferred_model || current.preferredModel,
    }));
    return saved;
  }, []);

  const uploadProfileImage = useCallback(async (file) => {
    const saved = await api.uploadAvatar(file);
    setUser((current) => ({
      ...current,
      hasProfileImage: true,
      profileImageUrl: `${saved.profile_image_url || "/api/me/avatar"}?t=${Date.now()}`,
    }));
    return saved;
  }, []);

  const removeProfileImage = useCallback(async () => {
    await api.deleteAvatar();
    setUser((current) => ({
      ...current,
      hasProfileImage: false,
      profileImageUrl: null,
    }));
  }, []);

  // Reload /api/me, e.g. after the admin changes their own access.
  const refreshUser = useCallback(async () => {
    const payload = await fetchMe({ force: true });
    setUser(userFromPayload(payload));
    return payload;
  }, []);

  const value = useMemo(
    () => ({ user, status, authError, updatePreferences, uploadProfileImage, removeProfileImage, refreshUser }),
    [user, status, authError, updatePreferences, uploadProfileImage, removeProfileImage, refreshUser],
  );

  return (
    <UserContext.Provider value={value}>
      {children}
    </UserContext.Provider>
  );
}

export function useUser() {
  const ctx = useContext(UserContext);
  if (!ctx) throw new Error("useUser must be used within UserProvider");
  return ctx;
}
