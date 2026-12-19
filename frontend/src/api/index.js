import { getLastRequestId, streamChat as streamModuleChat } from "./client.js";
import * as hub from "./hub.js";
import * as profile from "./profile.js";
import * as aladdin from "./aladdin.js";
import * as aladdinV2 from "./aladdin-v2.js";
import * as retailAi from "./retail-ai.js";
import * as admin from "./admin.js";
import { connectorsApi } from "../connectors/api.js";

const BY_MODULE = {
  [aladdin.MODULE_ID]: aladdin,
  [aladdinV2.MODULE_ID]: aladdinV2,
};

function moduleApi(moduleId) {
  const mod = BY_MODULE[moduleId];
  if (!mod) throw new Error(`Unknown module '${moduleId}'.`);
  return mod;
}

/**
 * Shared API surface used across Hub, Profile, Chat, and module pages.
 * Module-specific helpers also live on api.aladdin / api.aladdinV2.
 */
export const api = {
  ...profile,
  modules: hub.modules,
  module: hub.module,
  conversation: hub.conversation,
  conversations: (moduleId) => moduleApi(moduleId).conversations(),
  dashboard: (moduleId) => moduleApi(moduleId).dashboard(),
  streamChat: (moduleId, payload, handlers, signal) =>
    streamModuleChat(moduleId, payload, handlers, signal),
  aladdin,
  aladdinV2,
  retailAi,
  admin,
  connectors: connectorsApi,
};

export { getLastRequestId };
export { hub, profile, aladdin, aladdinV2, retailAi, admin, connectorsApi as connectors };
