import { Navigate, Route, Routes } from "react-router-dom";
import Hub from "./pages/Hub.jsx";
import Profile from "./pages/Profile.jsx";
import Admin from "./pages/Admin.jsx";
import { ConnectorsPage } from "./connectors/index.js";
import AladdinV2Module from "./pages/modules/aladdin-v2/index.jsx";
import RetailAIModule from "./pages/modules/retail-ai/index.jsx";
import { useUser } from "./context/index.js";
import { landingPath } from "./lib/access.js";

/** `/` is the hub, unless the user only has one module and no hub access. */
function Home() {
  const { user } = useUser();
  const to = landingPath(user);
  return to === "/" ? <Hub /> : <Navigate to={to} replace />;
}

export default function App() {
  const { status } = useUser();
  if (status === "loading") return null;

  return (
    <Routes>
      <Route path="/" element={<Home />} />
      <Route path="/profile" element={<Profile />} />
      <Route path="/admin" element={<Admin />} />
      <Route path="/connectors" element={<ConnectorsPage />} />
      <Route path="/connectors/:connectorId" element={<ConnectorsPage />} />
      <Route path="/aladdin-v2/*" element={<AladdinV2Module />} />
      <Route path="/retail-ai/*" element={<RetailAIModule />} />
      <Route path="/cost/*" element={<Navigate to="/aladdin-v2" replace />} />
      <Route path="/m/cost" element={<Navigate to="/aladdin-v2" replace />} />
      <Route path="/m/aladdin-v2" element={<Navigate to="/aladdin-v2" replace />} />
      <Route path="/m/retail-ai" element={<Navigate to="/retail-ai" replace />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
