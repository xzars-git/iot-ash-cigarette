/**
 * "Check the desk": take a photo with the phone, the server looks for ash in it, and only if it finds some does the app
 * offer Start cleaning (a job with trigger "phone"; the Clean now bar stays the plain manual start). The check moves
 * nothing: it is the same model as the webcam, on one photo, so the webcam model works only after you have said go.
 * The server does not link a check to the job that follows: "phone" is a label for the Records, not a lock.
 *
 * The photo comes from <input type=file capture>: on a phone that opens the camera, on a desktop a file chooser.
 * Steps: idle → checking → result (the photo with the ash outlined, what was found) or an error (the server's reason).
 * A result is dropped when a job starts: after the job it would show a desk that is already clean, with a live button.
 *
 * Data flow: photo ──deskPhoto.shrinkPhoto──▶ api/client.checkDesk ──▶ result ──▶ [Start cleaning] ──▶ api/client.cleanNow("phone")
 */
import { useEffect, useRef, useState, type ChangeEvent } from "react";
import { ApiError, checkDesk, cleanNow } from "../api/client";
import type { CheckResult } from "../api/types";
import type { LiveState } from "../state/live";
import { checkSummary } from "../state/outcome";
import { shrinkPhoto } from "./deskPhoto";

type Step = { name: "idle" } | { name: "checking" } | { name: "result"; result: CheckResult } | { name: "error"; message: string };

const failure = (error: unknown) => (error instanceof ApiError ? error.message : "The server did not answer.");

export function DeskCheck({ state, onCommand }: { state: LiveState; onCommand: () => void }) {
  const [step, setStep] = useState<Step>({ name: "idle" });
  const [starting, setStarting] = useState(false);
  const picker = useRef<HTMLInputElement>(null);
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
    const show = (next: Step) => id === latest.current && setStep(next);
    setStep({ name: "checking" });
    let photo: Blob;
    try {
      photo = await shrinkPhoto(file);
    } catch {
      return show({ name: "error", message: "This photo could not be read here. Try a JPEG." });
    }
    try {
      show({ name: "result", result: await checkDesk(photo) });
    } catch (error) {
      show({ name: "error", message: failure(error) });
    }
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

  return (
    <section className="check" aria-labelledby="check-title">
      <h2 id="check-title" className="caption">Check the desk</h2>
      <p className="reason">Take a photo. The server looks for ash before the robot moves.</p>
      <input ref={picker} type="file" accept="image/*" capture="environment" hidden onChange={check} />
      <button className="button" disabled={!canCheck} onClick={() => picker.current?.click()}>
        {step.name === "checking" ? "Checking…" : "Take a photo"}
      </button>
      {!idle && <p className="check-note">A job is running. Check again when it ends.</p>}
      {step.name === "error" && <p className="error" role="alert">{step.message}</p>}
      {step.name === "result" && <Result result={step.result} canStart={idle && !starting} onStart={clean} />}
    </section>
  );
}

function Result({ result, canStart, onStart }: { result: CheckResult; canStart: boolean; onStart: () => void }) {
  const { headline, detail } = checkSummary(result);
  return (
    <div className="check-result">
      <img src={`data:image/jpeg;base64,${result.photo}`} alt={result.ash ? "Your photo with the ash outlined" : "Your photo: no ash found"} />
      <div aria-live="polite">
        <p className="check-headline">{headline}</p>
        <p className="check-note">{detail}</p>
      </div>
      {result.ash && <button className="button primary" disabled={!canStart} onClick={onStart}>Start cleaning</button>}
    </div>
  );
}
