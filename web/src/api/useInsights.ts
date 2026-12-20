/**
 * Loads the Insights numbers for one source and keeps them current: it asks again when the source changes and when
 * `refreshKey` changes (the Insights page passes the newest job, so a job that just finished shows up without a reload).
 * One request at a time matters little here (a page of numbers), but an old answer must never replace a newer one:
 * the data is kept with the source it was asked for, and the page shows it only while that is still the source on screen.
 *
 * Data flow: (source, refreshKey) ──▶ api/client.getInsights ──▶ { data, error } ──▶ pages/Insights.tsx
 */
import { useEffect, useState } from "react";
import { demoInsights } from "../demo/insights";
import { isDemo } from "../demo/player";
import type { Insights, InsightsSource } from "./types";
import { ApiError, getInsights } from "./client";

export const INSIGHT_DAYS = 30;

export function useInsights(source: InsightsSource, refreshKey: unknown) {
  const [data, setData] = useState<Insights | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let current = true; // false once the source changed or the page closed: that answer is no longer wanted
    setError("");
    if (isDemo()) {
      setData(demoInsights(source)); // ?demo has no server to ask
      return;
    }
    getInsights(source, INSIGHT_DAYS)
      .then((next) => current && setData(next))
      .catch((failure) => current && setError(failure instanceof ApiError ? failure.message : "The server did not answer."));
    return () => {
      current = false;
    };
  }, [source, refreshKey]);

  return { data: data?.source === source ? data : null, error };
}
