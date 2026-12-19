import {
  FolderKanban,
  MessageCircle,
  MessageSquare,
  SlidersHorizontal,
} from "lucide-react";
import { useEffect, useRef } from "react";
import { Navigate, Route, Routes, useLocation, useParams } from "react-router-dom";
import ModuleLayout from "../ModuleLayout.jsx";
import ChatDock from "./assistant/ChatDock.jsx";
import { AladdinV2AssistantProvider, useAladdinV2Assistant } from "./assistant/pageContext.jsx";
import AssistantPage, { ASSISTANT } from "./assistant-page/AssistantPage.jsx";
import { AssistantStoreProvider } from "./assistant-page/useAssistantStore.jsx";
import Personalization from "./Personalization.jsx";
import ProjectsPage, { PROJECTS_PATH } from "./projects/ProjectsPage.jsx";

const BASE = "/aladdin-v2";
const CHAT = `${BASE}/chat`;
const PERSONALIZATION = `${BASE}/personalization`;

// Entries with `hidden: true` stay routed but are omitted from the sidebar.
const NAV_ALL = [
  { to: ASSISTANT, label: "Assistant", icon: MessageSquare, match: "assistant" },
  { to: PROJECTS_PATH, label: "Projects", icon: FolderKanban, match: "projects" },
  { to: PERSONALIZATION, label: "Personalization", icon: SlidersHorizontal, match: "personalization" },
  { to: CHAT, label: "Assistant", icon: MessageCircle, match: "chat", hidden: true },
];
const NAV = NAV_ALL.filter((link) => !link.hidden);

// Old /aladdin-v2/chat links redirect into the Assistant page.
function OpenAssistant() {
  const location = useLocation();
  const { conversationId } = useParams();
  const { ask, open } = useAladdinV2Assistant();
  const asked = useRef(false);
  const draft = typeof location.state?.draft === "string" ? location.state.draft : "";
  useEffect(() => {
    if (asked.current) return;
    asked.current = true;
    if (draft) ask(draft);
    else open({ conversationId });
  }, [ask, open, draft, conversationId]);
  return <Navigate to={conversationId ? `${ASSISTANT}/c/${conversationId}` : ASSISTANT} replace />;
}

export default function AladdinV2Module() {
  const { pathname } = useLocation();
  const inProjectWorkspace =
    pathname.startsWith(`${PROJECTS_PATH}/`) && pathname !== `${PROJECTS_PATH}/`;

  return (
    <AladdinV2AssistantProvider>
      <AssistantStoreProvider>
        <Routes>
          <Route
            element={
              <ModuleLayout
                moduleId="aladdin-v2"
                title="Aladdin V2"
                railLabel="Diggibyte AI Aladdin V2"
                basePath={BASE}
                chatPath={ASSISTANT}
                navLinks={NAV}
                allPagesDashboard
                hideRail={inProjectWorkspace}
              />
            }
          >
            <Route index element={<Navigate to={ASSISTANT} replace />} />
            <Route path="assistant/*" element={<AssistantPage />} />
            <Route path="projects/*" element={<ProjectsPage />} />
            <Route path="personalization" element={<Personalization />} />
            <Route path="matrix" element={<Navigate to={PERSONALIZATION} replace />} />
            <Route path="chat" element={<OpenAssistant />} />
            <Route path="chat/c/:conversationId" element={<OpenAssistant />} />
            <Route path="*" element={<Navigate to={ASSISTANT} replace />} />
          </Route>
        </Routes>
      </AssistantStoreProvider>
      {/* Mounted once for the whole module, hidden on pages with their own chat UI. */}
      <ChatDock />
    </AladdinV2AssistantProvider>
  );
}
