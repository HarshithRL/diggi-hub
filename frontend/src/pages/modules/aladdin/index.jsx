import { House, MessageCircle } from "lucide-react";
import { Navigate, Route, Routes } from "react-router-dom";
import Chat from "../../../components/chat/Chat.jsx";
import ModuleLayout from "../ModuleLayout.jsx";
import Dashboard from "./Dashboard.jsx";
import { AladdinProvider } from "./store.jsx";

const BASE = "/aladdin";
const CHAT = `${BASE}/chat`;

const NAV = [
  { to: BASE, label: "Home", icon: House, match: "dashboard" },
  { to: CHAT, label: "Assistant", icon: MessageCircle, match: "chat" },
];

function AladdinChat() {
  return (
    <Chat
      moduleId="aladdin"
      basePath={CHAT}
      embedded
      hideRail
    />
  );
}

export default function AladdinModule() {
  return (
    <AladdinProvider>
      <Routes>
        <Route
          element={
            <ModuleLayout
              moduleId="aladdin"
              title="Aladdin"
              railLabel="Diggibyte AI Aladdin"
              basePath={BASE}
              chatPath={CHAT}
              navLinks={NAV}
            />
          }
        >
          <Route index element={<Dashboard />} />
          <Route path="chat" element={<AladdinChat />} />
          <Route path="chat/c/:conversationId" element={<AladdinChat />} />
          <Route path="*" element={<Navigate to={BASE} replace />} />
        </Route>
      </Routes>
    </AladdinProvider>
  );
}
