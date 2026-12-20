/**
 * The right-hand figure of a deck slide: the proof beside the claim. Draws whichever the slide has, in this order:
 * a real picture from the project, the training curve, a flow diagram (with its loop back, when it repeats),
 * before / after bars drawn to scale, a comparison or system-design table, the attempts that failed first, and the
 * measured numbers.
 *
 * Data flow: pages/Deck.tsx (current Slide) ──props──▶ Evidence ──▶ picture / TrainingChart / flow / bars / table / attempts / facts
 */
import { hasEvidence, type Attempt, type Slide } from "./types";
import { TrainingChart } from "./TrainingChart";

export function Evidence({ slide }: { slide: Slide }) {
  const { picture, chart, flow, loop, bars, table, attempts, facts } = slide;
  if (!hasEvidence(slide)) return null;
  return (
    <div className="evidence">
      {picture && (
        <figure className="picture">
          <img src={picture.src} alt={picture.alt} />
          <figcaption>{picture.caption}</figcaption>
        </figure>
      )}
      {chart && <TrainingChart />}
      {flow && <Flow steps={flow} loop={loop} />}
      {bars && <Bars bars={bars} />}
      {table && <Sheet table={table} />}
      {attempts && <Attempts attempts={attempts} />}
      {facts && (
        <dl className="facts-big">
          {facts.map((fact) => (
            // the mono face is for measured values only (web/DESIGN.md), so a word like "Backend" stays in Supreme
            <div key={fact.label}><dt>{fact.label}</dt><dd className={/\d/.test(fact.value) ? "num" : undefined}>{fact.value}</dd></div>
          ))}
        </dl>
      )}
    </div>
  );
}

/** Boxes joined by arrows; a repeating flow gets a return line under it that says what sends it back. */
function Flow({ steps, loop }: { steps: string[]; loop?: string }) {
  return (
    <div className={loop ? "flow-diagram looping" : "flow-diagram"}>
      <ol className="flow" aria-label="Flow">
        {steps.map((step, i) => <li key={`${step}-${i}`}>{step}</li>)}
      </ol>
      {loop && <p className="flow-loop">↺ {loop}</p>}
    </div>
  );
}

/** Before / after, each bar's length in proportion to the largest, so the drop reads at a glance. */
function Bars({ bars }: { bars: NonNullable<Slide["bars"]> }) {
  const largest = Math.max(...bars.map((bar) => bar.value));
  return (
    <dl className="bars">
      {bars.map((bar) => (
        <div key={bar.label}>
          <dt>{bar.label}</dt>
          <dd><span style={{ width: `${(bar.value / largest) * 100}%` }} /><b className="num">{bar.value}</b></dd>
        </div>
      ))}
    </dl>
  );
}

/** A plain table; the first column names each row, so it is a row header for screen readers. */
function Sheet({ table }: { table: NonNullable<Slide["table"]> }) {
  return (
    <table className="sheet">
      <thead><tr>{table.head.map((cell, i) => <th key={i} scope="col">{cell}</th>)}</tr></thead>
      <tbody>
        {table.rows.map((row) => (
          <tr key={row[0]}>
            <th scope="row">{row[0]}</th>
            {row.slice(1).map((cell, i) => <td key={i}>{cell}</td>)}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** Numbered tries: what I did, what the result showed, what I changed. The middle line is the turning point. */
function Attempts({ attempts }: { attempts: Attempt[] }) {
  return (
    <ol className="attempts" aria-label="Attempts that failed first">
      {attempts.map((attempt) => (
        <li key={attempt.tried}>
          <p><span className="caption">Tried</span>{attempt.tried}</p>
          <p className="saw"><span className="caption">Saw</span>{attempt.saw}</p>
          <p className="changed"><span className="caption">Changed</span>{attempt.changed}</p>
        </li>
      ))}
    </ol>
  );
}
