/**
 * The app shell: the top bar (name, the pages, live indicator) and the current page. It owns the one server
 * connection (useLive) and hands the state to the pages, so switching pages never reconnects. The page is kept
 * in the URL hash (#live, #build, #system, #records, #deck), so a reload stays on it. Live, How it works and the Deck are loaded
 * on first visit: they carry three.js.
 */
import { lazy, Suspense, useEffect, useState } from "react";
import { useLive } from "./api/useLive";
import { TokenPrompt } from "./components/TokenPrompt";
import { Insights } from "./pages/Insights";
import { Records } from "./pages/Records";

const Live = lazy(() => import("./pages/Live"));
const System = lazy(() => import("./pages/System"));
const Deck = lazy(() => import("./pages/Deck"));
const SensorNode = lazy(() => import("./pages/SensorNode"));
const Build = lazy(() => import("./pages/Build"));

const PAGES = { live: "Live", insights: "Insights", node: "Sensor node", build: "Build", records: "Records", system: "How it works", deck: "Deck" } as const;
type Page = keyof typeof PAGES;

const pageFromHash = (): Page => {
  const name = window.location.hash.slice(1).split("/")[0]; // #deck/4: the deck keeps its slide after the slash
  return name in PAGES ? (name as Page) : "live";
};

export function App() {
  const { state, refresh } = useLive();
  const [page, setPage] = useState<Page>(pageFromHash);

  useEffect(() => {
    const onHash = () => setPage(pageFromHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  return (
    <>
      <header className="topbar">
        <h1>Ash Sweeper</h1>
        <nav className="tabs" aria-label="Pages">
          {(Object.keys(PAGES) as Page[]).map((name) => (
            <a key={name} href={`#${name}`} aria-current={page === name ? "page" : undefined}>{PAGES[name]}</a>
          ))}
        </nav>
        <span className={state.connected ? "live-dot on" : "live-dot"} aria-live="polite">
          <span>{state.connected ? "Live" : "Connecting"}{state.sim && <span className="sim-note">, simulated robot</span>}</span>
        </span>
      </header>
      {state.authRequired && <TokenPrompt />}
      <main className={`page-${page}`}>
        <Suspense fallback={<div className="loading" role="status">Loading the 3D view</div>}>
          {page === "live" && <Live state={state} refresh={() => void refresh()} />}
          {page === "system" && <System state={state} />}
          {page === "insights" && <Insights state={state} />}
          {page === "node" && <SensorNode state={state} />}
          {page === "build" && <Build />}
          {page === "records" && <Records state={state} />}
          {page === "deck" && <Deck />}
        </Suspense>
      </main>
    </>
  );
}
