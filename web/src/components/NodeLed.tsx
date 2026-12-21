/**
 * A virtual copy of the sensor board's RGB LED, drawn as a lens, so the board's colour language can be shown without the hardware and
 * checked against the real LED when it is in front of you. The colour is a CSS variable, `--lamp`, set on the page's hero by the class
 * from lampClass(): the lens, the status rule, the number's dot and the chart's newest point all read the same variable, so they
 * always agree (pages/node.css has the colours and the timing).
 *
 *     ok       white → yellow → blue → purple, 4 s round, gliding        fault   that part's colour, blinking
 *     alarm    red, blinking                                             offline grey, off
 *
 * The blink is 2 Hz, not the board's 4 Hz: a web page should stay under three flashes a second. Under "reduce motion" there is no
 * animation: the lens shows one still colour for the state, and the sentence beside it says the rest.
 *
 * Data flow: state/node.ledState ──▶ lampClass ──▶ the hero's class (sets --lamp) ──▶ this lens and everything that reads --lamp
 */
import type { LedState } from "../state/node";
import { ledSummary } from "../state/node";

/** The class that sets the page's lamp colour for a state: the faults get their own, because each has its own colour. */
export function lampClass(state: LedState): string {
  if (state.kind !== "fault") return `lamp-${state.kind}`;
  return state.parts.length > 1 ? "lamp-fault-both" : state.parts[0] === "camera" ? "lamp-fault-camera" : "lamp-fault-sensor";
}

export function NodeLed({ state }: { state: LedState }) {
  const blinking = state.kind === "alarm" || state.kind === "fault";
  return <span className={`node-led ${blinking ? "blink" : ""}`} role="img" aria-label={`The board's LED: ${ledSummary(state)}`} />;
}
