/**
 * The whole robot's wiring on one sheet: every GPIO that gets a wire, sorted by number, with the part and its pin; and
 * the pins that must stay free. It is the pin map (docs/pin-map.md) as a table you can read while you hold the wire.
 *
 * Data flow: state/blueprint.ts (pinTable, NEVER_USE) ──▶ this table
 */
import { NEVER_USE, pinTable } from "../state/blueprint";

export function PinTable() {
  const rows = pinTable();
  return (
    <div className="pin-grid">
      <table className="pin-table">
        <caption className="caption">Pins that get a wire</caption>
        <thead>
          <tr><th scope="col">GPIO</th><th scope="col">Part</th><th scope="col">Its pin</th></tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={`${row.gpio}-${row.part}-${row.pin}`}>
              <td className="num">{row.gpio}</td>
              <td>{row.part}</td>
              <td>{row.pin}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <table className="pin-table">
        <caption className="caption">Pins to leave alone</caption>
        <thead>
          <tr><th scope="col">GPIO</th><th scope="col">Why</th></tr>
        </thead>
        <tbody>
          {NEVER_USE.map((row) => (
            <tr key={row.pins}>
              <td className="num">{row.pins}</td>
              <td>{row.why}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
