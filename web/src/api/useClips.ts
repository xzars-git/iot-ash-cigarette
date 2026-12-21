/**
 * The newest gas clips (their descriptions), loaded when the page opens and again when `refreshKey` changes (Records passes the
 * newest alert's id: a gas alarm raises an alert, so a new clip shows up without a reload). ?demo has no server, so it has none.
 *
 * Data flow: refreshKey ──▶ api/client.getClips ──▶ Clip[] ──▶ components/GasReplays.tsx
 */
import { useEffect, useState } from "react";
import { isDemo } from "../demo/player";
import { getClips } from "./client";
import type { Clip } from "./types";

export function useClips(refreshKey: unknown): Clip[] {
  const [clips, setClips] = useState<Clip[]>([]);

  useEffect(() => {
    if (isDemo()) return;
    let current = true; // false once the page closed or the key changed: that answer is no longer wanted
    getClips()
      .then((next) => current && setClips(next))
      .catch(() => undefined); // the list simply stays as it was: a failed refresh is not worth an error on a history page
    return () => {
      current = false;
    };
  }, [refreshKey]);

  return clips;
}
