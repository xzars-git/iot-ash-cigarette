/**
 * The "How it works" page: the whole system as one 3D world (desk, robot, webcam, the server's blocks, broker,
 * this page) with packets flying between the parts. Click a part to zoom in; the column beside it explains that
 * part with its live numbers. Breadcrumb or Esc zooms out. Loaded lazily by App.tsx (it carries three.js).
 *
 * Data flow: App (useLive state) ──▶ System ──▶ scene/World (3D) + scene/Cards (the explanation column)
 */
import { useEffect, useState } from "react";
import { FocusCard } from "../scene/Cards";
import { PARENT, type Focus } from "../scene/layout";
import { World } from "../scene/World";
import type { LiveState } from "../state/live";

export default function System({ state }: { state: LiveState }) {
  const [focus, setFocus] = useState<Focus>("world");

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setFocus((current) => PARENT[current] ?? "world");
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  return (
    <div className="system">
      <section className="world" aria-label="3D view of the whole system: click a part to zoom in">
        <World state={state} focus={focus} onFocus={setFocus} />
      </section>
      <FocusCard state={state} focus={focus} onFocus={setFocus} />
    </div>
  );
}
