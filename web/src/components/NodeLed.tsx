/**
 * A virtual copy of the sensor board's RGB LED, so the board's colour language can be shown without the hardware, and checked against
 * the real LED when it is in front of you. The colours and blinking are CSS animations (pages/node.css), so the browser does the timing:
 *
 *     ok       a solid colour a second: white, yellow, blue, purple          fault     that part's colour blinking fast
 *     alarm    red blinking fast                                              offline   grey, off
 *
 * Under "reduce motion" the animations are off and the LED shows one still colour for the state: the sentence beside it says the rest.
 *
 * Data flow: state/node.ledState ──▶ this component ──▶ CSS class ──▶ pages/node.css
 */
import type { LedState } from "../state/node";
import { ledSummary } from "../state/node";

/** The CSS class for a state: the faults get their own, because each has its own colour. */
function ledClass(state: LedState): string {
  if (state.kind !== "fault") return state.kind;
  return state.parts.length > 1 ? "fault-both" : state.parts[0] === "camera" ? "fault-camera" : "fault-sensor";
}

export function NodeLed({ state }: { state: LedState }) {
  return <span className={`node-led ${ledClass(state)}`} role="img" aria-label={`The board's LED: ${ledSummary(state)}`} />;
}
