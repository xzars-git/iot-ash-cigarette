/**
 * The selected part in words: its number in the build order, where it goes, how to fix it, and its wires as a small
 * table. It is the tutorial half of the Build page; the drawing is the picture half.
 *
 * Data flow: the page's selected Placed (state/blueprint.ts) ──▶ this card
 */
import { BLUEPRINT, numberOf, type Placed } from "../state/blueprint";

export function PartCard({ part, level }: { part: Placed; level: string }) {
  return (
    <article className="part-card" aria-live="polite">
      <p className="caption">Part {numberOf(part.id)} of {BLUEPRINT.length} · {level}{part.planned && <span className="tag-planned">not bought yet</span>}</p>
      <h3>{part.name}</h3>
      <dl>
        <dt>Where it goes</dt>
        <dd>{part.where}</dd>
        <dt>How to fit it</dt>
        <dd>{part.how}</dd>
      </dl>
      {part.wires.length === 0 ? <p className="muted small">No wires to connect.</p> : (
        <table className="wire-table">
          <caption className="caption">Wires</caption>
          <tbody>
            {part.wires.map((wire) => (
              <tr key={wire.pin}>
                <th scope="row">{wire.pin}</th>
                <td className="num">{wire.to}</td>
                <td className="muted small">{wire.note}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </article>
  );
}
