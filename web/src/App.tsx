/**
 * The app shell: the top bar (name, menu, live indicator) and the current page. It owns the one server connection
 * (useLive) and hands the state to the pages, so switching pages never reconnects.
 * Menus: Dashboard now; Simulation arrives in Phase C (docs/web-app-plan.md).
 */
import { useLive } from "./api/useLive";
import { Dashboard } from "./pages/Dashboard";

export function App() {
  const { state, refresh } = useLive();
  return (
    <>
      <header className="topbar">
        <h1>Ash <span>Sweeper</span></h1>
        <nav className="tabs" aria-label="Pages">
          <button aria-current="page">Dashboard</button>
          <button disabled title="Phase C: the 3D control room">Simulation · soon</button>
        </nav>
        <span className="live" aria-live="polite">
          {state.connected ? "● live" : "○ connecting…"}{state.sim ? " · simulation" : ""}
        </span>
      </header>
      <main>
        <Dashboard state={state} refresh={() => void refresh()} />
      </main>
    </>
  );
}
