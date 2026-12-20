/** Entry point: mounts the app and the shared styles, and registers the service worker (public/sw.js) in a built app. */
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import "./styles.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);

// Only a built app, and only where the browser allows it (HTTPS or localhost): on a plain LAN link there is no install.
if (import.meta.env.PROD && "serviceWorker" in navigator && window.isSecureContext) {
  window.addEventListener("load", () => void navigator.serviceWorker.register("/sw.js").catch((error) => console.warn("service worker not registered:", error)));
}
