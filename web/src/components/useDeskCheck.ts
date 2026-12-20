/**
 * The state and actions behind "Check the desk" (the view is DeskCheck.tsx): take a photo, ask the server if it shows
 * ash, then start a job with trigger "phone". Steps: idle → checking → result or error. A result is dropped when a job
 * starts: after the job it would show a desk that is already clean, with a live button.
 *
 * Data flow: photo ──deskPhoto.shrinkPhoto──▶ api/client.checkDesk ──▶ step ──▶ start ──▶ api/client.cleanNow("phone")
 */
import { useEffect, useRef, useState, type ChangeEvent } from "react";
import { ApiError, checkDesk, cleanNow } from "../api/client";
import type { CheckResult } from "../api/types";
import type { LiveState } from "../state/live";
import { shrinkPhoto } from "./deskPhoto";

type Step = { name: "idle" } | { name: "checking" } | { name: "result"; result: CheckResult } | { name: "error"; message: string };

const failure = (error: unknown) => (error instanceof ApiError ? error.message : "The server did not answer.");

/** One photo → the step to show: its result, or the reason it failed. The two try blocks are separate on purpose: a
 * photo the browser cannot read is the user's file, a failed request is the network, and the message must say which. */
async function checkPhoto(file: File): Promise<Step> {
  let photo: Blob;
  try {
    photo = await shrinkPhoto(file);
  } catch {
    return { name: "error", message: "This photo could not be read here. Try a JPEG." };
  }
  try {
    return { name: "result", result: await checkDesk(photo) };
  } catch (error) {
    return { name: "error", message: failure(error) };
  }
}

/** → the current step, whether the robot is idle, and the two actions: check(photo input event) and clean(). */
export function useDeskCheck(state: LiveState, onCommand: () => void) {
  const [step, setStep] = useState<Step>({ name: "idle" });
  const [starting, setStarting] = useState(false);
  const latest = useRef(0); // the newest request: an older answer that arrives late is ignored, and so is any answer after unmount
  const busy = useRef(false); // a start already sent: a second tap before the screen redraws does nothing
  const idle = !state.mission || state.mission.phase === "IDLE";
  const canCheck = idle && step.name !== "checking" && !starting; // plain REST: it does not need the live /ws stream

  useEffect(() => () => void (latest.current = -1), []);
  useEffect(() => {
    if (!idle) setStep((now) => (now.name === "result" ? { name: "idle" } : now)); // a job started: that photo is history
  }, [idle]);

  const check = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = ""; // the same photo can be chosen again
    if (!file || !canCheck) return;
    const id = ++latest.current;
    setStep({ name: "checking" });
    const next = await checkPhoto(file);
    if (id === latest.current) setStep(next);
  };

  const clean = async () => {
    if (busy.current) return;
    busy.current = true;
    setStarting(true);
    try {
      await cleanNow("phone");
      onCommand();
      setStep({ name: "idle" });
    } catch (error) {
      setStep({ name: "error", message: failure(error) });
    } finally {
      busy.current = false;
      setStarting(false);
    }
  };

  return { step, idle, canCheck, starting, check, clean };
}
