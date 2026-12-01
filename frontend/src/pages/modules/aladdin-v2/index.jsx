import {
  Database,
  Gauge,
  Layers,
  LayoutGrid,
  MessageCircle,
  MessageSquare,
  Scissors,
  Timer,
} from "lucide-react";
import { useEffect, useRef } from "react";
import { Navigate, Route, Routes, useLocation, useParams } from "react-router-dom";
import ModuleLayout from "../ModuleLayout.jsx";
import ChatDock from "./assistant/ChatDock.jsx";
import { AladdinV2AssistantProvider, useAladdinV2Assistant } from "./assistant/pageContext.jsx";
import Cockpit from "./Cockpit.jsx";
import CostBlocks from "./CostBlocks.jsx";
import DataPage from "./DataPage.jsx";
import Downtime from "./Downtime.jsx";
import Matrix from "./Matrix.jsx";
import Scrap from "./Scrap.jsx";
import AssistantPage, { ASSISTANT } from "./assistant-page/AssistantPage.jsx";
import { AssistantStoreProvider } from "./assistant-page/useDummyAssistant.jsx";
import { usePlantQuery } from "./plant.jsx";

const BASE = "/aladdin-v2";
const CHAT = `${BASE}/chat`;

// Entries with `hidden: true` stay routed but are omitted from the sidebar.
const NAV_ALL = [
  { to: BASE, label: "Cockpit", icon: Gauge, match: "dashboard" },
  { to: `${BASE}/blocks`, label: "cost blocks", icon: Layers, match: "blocks" },
  { to: `${BASE}/downtime`, label: "Downtime", icon: Timer, match: "downtime", hidden: true },
  { to: `${BASE}/scrap`, label: "Scrap", icon: Scissors, match: "scrap" },
  { to: `${BASE}/matrix`, label: "Matrix", icon: LayoutGrid, match: "matrix" },
  { to: ASSISTANT, label: "Assistant", icon: MessageSquare, match: "assistant" },
  { to: CHAT, label: "Assistant", icon: MessageCircle, match: "chat", hidden: true },
  { to: `${BASE}/data`, label: "Data", icon: Database, match: "data", hidden: true },
];
const NAV = NAV_ALL.filter((link) => !link.hidden);

// Pages that take ?plant= keep it when you move between them.
const PLANT_PAGES = new Set(["dashboard", "blocks", "matrix"]);

// Old /aladdin-v2/chat links (and the rail's Assistant tab) open the dock, then land on the cockpit.
function OpenAssistant() {
  const location = useLocation();
  const { conversationId } = useParams();
  const { ask, open } = useAladdinV2Assistant();
  const q = usePlantQuery();
  const asked = useRef(false);
  const draft = typeof location.state?.draft === "string" ? location.state.draft : "";
  useEffect(() => {
    if (asked.current) return; // StrictMode runs effects twice; ask once.
    asked.current = true;
    if (draft) ask(draft);
    else open({ conversationId });
  }, [ask, open, draft, conversationId]);
  return <Navigate to={BASE + q} replace />;
}

export default function AladdinV2Module() {
  const q = usePlantQuery();
  const navLinks = NAV.map((n) => (PLANT_PAGES.has(n.match) ? { ...n, to: n.to + q } : n));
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
                chatPath={CHAT}
                navLinks={navLinks}
                allPagesDashboard
              />
            }
          >
            <Route index element={<Cockpit />} />
            <Route path="blocks" element={<CostBlocks />} />
            <Route path="downtime" element={<Downtime />} />
            <Route path="scrap" element={<Scrap />} />
            <Route path="matrix" element={<Matrix />} />
            <Route path="chat" element={<OpenAssistant />} />
            <Route path="chat/c/:conversationId" element={<OpenAssistant />} />
            <Route path="assistant/*" element={<AssistantPage />} />
            <Route path="data" element={<DataPage />} />
            <Route path="*" element={<Navigate to={BASE} replace />} />
          </Route>
        </Routes>
      </AssistantStoreProvider>
      {/* Mounted once for the whole cost module, so the conversation survives page changes. */}
      <ChatDock />
    </AladdinV2AssistantProvider>
  );
}
