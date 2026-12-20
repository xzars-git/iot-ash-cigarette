/**
 * The deck's training chart: run 5's val mask mAP50 for every epoch, from deck/training.json (written by
 * ml/tools/deck_figures.py from the run's results.csv). It answers "did it actually learn, and when did it stop
 * getting better?" with the real curve instead of one final number.
 *
 * Plain SVG, no chart library: one line, two gridlines and the best epoch marked. The data is static, so the path
 * is computed once at module load.
 */
import training from "./training.json";

const W = 600;
const H = 170;
const scores = training.map50;
const best = scores.indexOf(Math.max(...scores));
const x = (epoch: number) => (epoch / (scores.length - 1)) * W;
const y = (score: number) => H - score * H; // mAP50 is 0..1, so the chart's height is the whole range
const path = scores.map((score, epoch) => `${epoch ? "L" : "M"}${x(epoch).toFixed(1)} ${y(score).toFixed(1)}`).join("");

export function TrainingChart() {
  return (
    <figure className="training">
      <svg viewBox={`-2 -8 ${W + 4} ${H + 16}`} role="img"
        aria-label={`Val mask mAP50 rises from ${scores[0]} to a best of ${scores[best]} at epoch ${best + 1} of ${scores.length}`}>
        {[0.5, 1].map((level) => <line key={level} className="grid" x1={0} x2={W} y1={y(level)} y2={y(level)} />)}
        <line className="axis" x1={0} x2={W} y1={H} y2={H} />
        <path d={path} />
        <circle cx={x(best)} cy={y(scores[best])} r={5} />
      </svg>
      <figcaption>
        Val mask mAP50 per epoch, {scores.length} epochs. Best <span className="num">{scores[best].toFixed(2)}</span> at
        epoch <span className="num">{best + 1}</span>; the lines are 0.5 and 1.
      </figcaption>
    </figure>
  );
}
