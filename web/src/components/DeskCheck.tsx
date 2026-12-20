/**
 * "Check the desk": take a photo with the phone, the server looks for ash in it, and only if it finds some does the app
 * offer Start cleaning (a job with trigger "phone"; the Clean now button stays the plain manual start). The check moves
 * nothing: it is the same model as the webcam, on one photo, so the webcam model works only after you have said go.
 * The server does not link a check to the job that follows: "phone" is a label for the Records, not a lock.
 *
 * On a phone this card is the main screen (see styles.css): one big button that is first "Take a photo", then, if the
 * photo shows ash, "Start cleaning" right under the verdict and above the photo, so no scrolling is needed. While a
 * job runs the card is only a note: the Stop bar is the one action then.
 *
 * The photo comes from <input type=file capture>: on a phone that opens the camera, on a desktop a file chooser.
 * State and requests: useDeskCheck.ts.
 */
import { useRef } from "react";
import type { CheckResult } from "../api/types";
import type { LiveState } from "../state/live";
import { checkAction, checkSummary } from "../state/outcome";
import { useDeskCheck } from "./useDeskCheck";

export function DeskCheck({ state, onCommand }: { state: LiveState; onCommand: () => void }) {
  const { step, idle, canCheck, starting, check, clean } = useDeskCheck(state, onCommand);
  const picker = useRef<HTMLInputElement>(null);
  const result = step.name === "result" ? step.result : null;
  const action = checkAction(idle, result);
  const takePhoto = () => picker.current?.click();

  return (
    <section className="check" aria-labelledby="check-title">
      <h2 id="check-title" className="caption">Check the desk</h2>
      {action === "none" && <p className="check-note">A job is running. Check again when it ends.</p>}
      {action === "take" && !result && <p className="reason">Take a photo. The server looks for ash before the robot moves.</p>}
      {result && <Verdict result={result} />}
      <input ref={picker} type="file" accept="image/*" capture="environment" hidden onChange={check} />
      {action === "start" && <button className="button primary" disabled={starting} onClick={clean}>Start cleaning</button>}
      {action === "take" && (
        <button className="button" disabled={!canCheck} onClick={takePhoto}>
          {step.name === "checking" ? "Checking…" : result ? "Take another photo" : "Take a photo"}
        </button>
      )}
      {result && <Photo result={result} />}
      {action === "start" && <button className="link" disabled={!canCheck} onClick={takePhoto}>Take another photo</button>}
      {step.name === "error" && <p className="error" role="alert">{step.message}</p>}
    </section>
  );
}

function Verdict({ result }: { result: CheckResult }) {
  const { headline, detail } = checkSummary(result);
  return (
    <div aria-live="polite">
      <p className="check-headline">{headline}</p>
      <p className="check-note">{detail}</p>
    </div>
  );
}

function Photo({ result }: { result: CheckResult }) {
  const alt = result.ash ? "Your photo with the ash outlined" : "Your photo: no ash found";
  return <img className="check-photo" src={`data:image/jpeg;base64,${result.photo}`} alt={alt} />;
}
