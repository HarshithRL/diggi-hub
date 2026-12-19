import {
  Activity,
  BookOpen,
  CheckCircle2,
  Cpu,
  Database,
  LayoutDashboard,
  ListChecks,
  MessageSquare,
  PieChart,
  ShieldCheck,
  UserCircle2,
} from "lucide-react";
import { Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import PageShell from "../../../components/layout/PageShell.jsx";
import RetailAssistantDock from "./assistant/RetailAssistantDock.jsx";
import RetailAssistantPage, { RETAIL_ASSISTANT } from "./assistant-page/RetailAssistantPage.jsx";
import { RetailAssistantStoreProvider } from "./assistant-page/useRetailAssistantStore.jsx";
import { BASE_PATH, PAGE_META, ROLES } from "./data.js";
import AgentOpsPage from "./pages/AgentOpsPage.jsx";
import AuditPage from "./pages/AuditPage.jsx";
import CommandCenterPage from "./pages/CommandCenterPage.jsx";
import Customer360Page from "./pages/Customer360Page.jsx";
import DataPipelinePage from "./pages/DataPipelinePage.jsx";
import ModelLabPage from "./pages/ModelLabPage.jsx";
import PlaybooksPage from "./pages/PlaybooksPage.jsx";
import ReviewQueuePage from "./pages/ReviewQueuePage.jsx";
import SegmentsPage from "./pages/SegmentsPage.jsx";
import WorklistPage from "./pages/WorklistPage.jsx";
import "./retail-ai.css";
import { RetailAIProvider, useRetailAI } from "./store.jsx";

const ICONS = {
  assistant: MessageSquare,
  command: LayoutDashboard,
  segments: PieChart,
  worklist: ListChecks,
  c360: UserCircle2,
  agentops: Activity,
  review: CheckCircle2,
  playbooks: BookOpen,
  model: Cpu,
  data: Database,
  audit: ShieldCheck,
};

function RetailAIShell() {
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const { role, roles, setRole, pendingCount, openAssistant, toast } = useRetailAI();
  const activeRole = roles[role] || roles.exec || ROLES.exec;
  const inAssistant = pathname === RETAIL_ASSISTANT || pathname.startsWith(`${RETAIL_ASSISTANT}/`);

  const navLinks = activeRole.nav
    .filter((key) => Boolean(PAGE_META[key]))
    .map((key) => ({
      to: PAGE_META[key].path,
      label: PAGE_META[key].label,
      icon: ICONS[key],
      match: key,
      badge: key === "review" ? pendingCount : 0,
    }));

  function handleSearchShortcut() {
    if (inAssistant) {
      document.querySelector(".ax-root textarea")?.focus();
    } else {
      openAssistant();
    }
  }

  const roleSlot = (
    <div className="rt-role-box">
      <label className="rt-role-label" htmlFor="rt-role-select">
        Viewing as
      </label>
      <select
        id="rt-role-select"
        className="rt-role-select"
        value={role}
        onChange={(e) => setRole(e.target.value, navigate)}
      >
        {Object.entries(roles).map(([key, meta]) => (
          <option key={key} value={key}>
            {meta.n}
          </option>
        ))}
      </select>
    </div>
  );

  return (
    <>
      <PageShell
        moduleId="retail-ai"
        title="Retail AI"
        basePath={BASE_PATH}
        chatPath={RETAIL_ASSISTANT}
        navLinks={navLinks}
        isChat={inAssistant}
        isDashboard={!inAssistant}
        railSlot={roleSlot}
        onSearchClick={handleSearchShortcut}
      >
        <Routes>
          <Route index element={<Navigate to={PAGE_META[activeRole.home].path} replace />} />
          <Route path="assistant/*" element={<RetailAssistantPage />} />
          <Route path="command" element={<CommandCenterPage />} />
          <Route path="segments" element={<SegmentsPage />} />
          <Route path="worklist" element={<WorklistPage />} />
          <Route path="c360" element={<Customer360Page />} />
          <Route path="c360/:customerId" element={<Customer360Page />} />
          <Route path="agentops" element={<AgentOpsPage />} />
          <Route path="review" element={<ReviewQueuePage />} />
          <Route path="playbooks" element={<PlaybooksPage />} />
          <Route path="model" element={<ModelLabPage />} />
          <Route path="data" element={<DataPipelinePage />} />
          <Route path="lineage" element={<DataPipelinePage />} />
          <Route path="audit" element={<AuditPage />} />
          <Route path="*" element={<Navigate to={PAGE_META[activeRole.home].path} replace />} />
        </Routes>
      </PageShell>

      <RetailAssistantDock />

      {toast ? (
        <div className="rt-toast" role="status" aria-live="polite">
          {toast}
        </div>
      ) : null}
    </>
  );
}

export default function RetailAIModule() {
  return (
    <RetailAIProvider>
      <RetailAssistantStoreProvider>
        <RetailAIShell />
      </RetailAssistantStoreProvider>
    </RetailAIProvider>
  );
}
