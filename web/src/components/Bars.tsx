/**
 * A bar chart as plain HTML and CSS: one flex row of bars, heights in percent, the first and last label under it.
 * No chart library: the Insights page draws two simple series, and a div per bar is readable, responsive and prints.
 * The chart itself is one image to a screen reader (role img + the sentence the page shows under it); the bars carry a
 * title, so hovering or long-pressing one reads its value.
 *
 * Data flow: pages/Insights.tsx (values + titles from the server's series, heights from state/insights.barHeights) ──▶ Bars
 */
import { barHeights } from "../state/insights";

export interface BarsProps {
  values: number[];
  titles: string[];          // one per bar: "2026-12-20: 3 ash patches cleaned"
  firstLabel: string;
  lastLabel: string;
  label: string;             // what the chart shows, for a screen reader
  highlight?: number;        // index of the bar to draw in the ember colour: the one the sentence under the chart is about
}

export function Bars({ values, titles, firstLabel, lastLabel, label, highlight }: BarsProps) {
  const heights = barHeights(values);
  return (
    <figure className="bars">
      <div className="bars-row" role="img" aria-label={label}>
        {heights.map((height, index) => (
          <span
            key={index}
            title={titles[index]}
            className={index === highlight ? "bar hot" : height === 0 ? "bar none" : "bar"}
            style={{ height: `${Math.max(height * 100, 2)}%` }}
          />
        ))}
      </div>
      <figcaption className="bars-axis num"><span>{firstLabel}</span><span>{lastLabel}</span></figcaption>
    </figure>
  );
}
