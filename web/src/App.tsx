/**
 * The app shell: the top bar (name, menu, live indicator) and the current page. It owns the one server connection
 * (useLive) and hands the state to the pages, so switching pages never reconnects. The page is kept in the URL hash
 * (#simulation), so a reload stays on it. The Simulation page is loaded on first visit: it carries three.js.
 */
import { lazy, Suspense, useEffect, useState } from "react";
import { useLive } from "./api/useLive";
import { Dashboard } from "./pages/Dashboard";

const Simulation = lazy(() => import("./pages/Simulation"));

type Page = "dashboard" | "simulation";
const pageFromHash = (): Page => (window.location.hash === "#simulation" ? "simulation" : "dashboard");

export function App() {
  const { state, refresh } = useLive();
  const [page, setPage] = useState<Page>(pageFromHash);

  useEffect(() => {
    const onHash = () => setPage(pageFromHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  const tab = (name: Page, label: string) => (
    <button aria-current={page === name ? "page" : undefined} onClick={() => { window.location.hash = name; }}>{label}</button>
  );

  return (
    <>
      <header className="topbar">
        <h1>Ash <span>Sweeper</span></h1>
        <nav className="tabs" aria-label="Pages">
          {tab("dashboard", "Dashboard")}
          {tab("simulation", "Simulation")}
        </nav>
        <span className="live" aria-live="polite">
          {state.connected ? "● live" : "○ connecting…"}{state.sim ? " · simulation" : ""}
        </span>
      </header>
      <main>
        {page === "dashboard" ? (
          <Dashboard state={state} refresh={() => void refresh()} />
        ) : (
          <Suspense fallback={<p className="empty">Loading the 3D view…</p>}>
            <Simulation state={state} refresh={() => void refresh()} />
          </Suspense>
        )}
      </main>
    </>
  );
}
