import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App.jsx";
import { UserProvider } from "./context/index.js";
import { ThemeProvider } from "./components/theme/ThemeProvider.jsx";
import ErrorBoundary from "./components/ErrorBoundary.jsx";
import { log } from "./lib/log.js";
import { api } from "./api/index.js";
import "./styles.css";

window.getFrontendLogs = async (limit = 50) => {
  const data = await api.getFrontendLogs(undefined, limit);
  console.log(`Frontend logs (${data.count} entries):`, data.logs);
  return data.logs;
};

window.addEventListener("error", (event) => log.error("uncaught_error", event.error || event.message));
window.addEventListener("unhandledrejection", (event) => log.error("unhandled_rejection", event.reason));

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <BrowserRouter>
      <UserProvider>
        <ThemeProvider>
          <ErrorBoundary>
            <App />
          </ErrorBoundary>
        </ThemeProvider>
      </UserProvider>
    </BrowserRouter>
  </React.StrictMode>,
);
