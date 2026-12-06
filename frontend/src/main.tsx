import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App";
import { AccessGate } from "./components/AccessGate";
import "./index.css";
import { PersonaProvider } from "./lib/persona";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <AccessGate>
        <PersonaProvider>
          <App />
        </PersonaProvider>
      </AccessGate>
    </BrowserRouter>
  </StrictMode>,
);
