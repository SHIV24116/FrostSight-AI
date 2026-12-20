import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, HashRouter } from "react-router-dom";

import "./index.css";
import App from "./App.jsx";

// Static demo links must survive a reload without server-side rewrites.
const demoOnly = import.meta.env.VITE_DEMO_MODE === "true";
const Router = demoOnly ? HashRouter : BrowserRouter;
const container = document.getElementById("root");

if (!container) {
  throw new Error("FrostSight AI requires a #root element in index.html.");
}

createRoot(container).render(
  <StrictMode>
    <Router>
      <App demoOnly={demoOnly} />
    </Router>
  </StrictMode>,
);
