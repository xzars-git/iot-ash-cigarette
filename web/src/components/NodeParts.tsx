/**
 * The board's parts as a row of lamps: each part with the colour it has on the board's LED and whether it works, so the legend of the LED
 * language and the status are one thing. The server knows the camera and the gas sensor from the board's status report; the Wi-Fi and the
 * server link it cannot tell apart (a board that cannot reach the server cannot say so), so they are one part: "Network", online or not.
 *
 * Data flow: Robot (online, health) ──▶ this row ──▶ pages/SensorNode.tsx
 */
import type { Robot } from "../api/types";

interface Part {
  name: string;
  colour: string; // the colour name, for the dot's CSS class
  ok: boolean | null; // null: not known yet (no status report)
}

const partsOf = (node: Robot): Part[] => [
  { name: "Camera", colour: "white", ok: node.health ? node.health.camera_ok : null },
  { name: "Gas sensor", colour: "yellow", ok: node.health ? node.health.gas_ok : null },
  { name: "Network", colour: "blue", ok: node.online },
];

export function NodeParts({ node }: { node: Robot }) {
  return (
    <ul className="parts-row" aria-label="Parts of the board">
      {partsOf(node).map(({ name, colour, ok }) => (
        <li key={name} className={ok === false ? "down" : ""}>
          <i className={`part-dot ${colour}`} aria-hidden="true" />
          <span>{name}</span>
          <span className="part-state">{ok === null ? "no report yet" : ok ? "ok" : "NOT working"}</span>
        </li>
      ))}
    </ul>
  );
}
