/**
 * Sensors & air: the newest value of each robot sensor plus a sparkline of the last ~10 minutes. The sparkline is a
 * plain SVG polyline: four small lines do not need a chart library.
 */
import type { TelemetryRow } from "../api/types";

const SENSORS: { key: keyof TelemetryRow; label: string; unit: string; digits: number }[] = [
  { key: "battery_v", label: "Battery", unit: "V", digits: 2 },
  { key: "temp_c", label: "Temperature", unit: "°C", digits: 1 },
  { key: "humidity", label: "Humidity", unit: "%", digits: 0 },
  { key: "gas_raw", label: "Air (MQ-135 raw)", unit: "", digits: 0 },
];

/** Values → SVG points in a 100 × 30 box; a flat series sits in the middle. */
export function sparkPoints(values: number[]): string {
  const low = Math.min(...values);
  const span = Math.max(...values) - low || 1;
  return values.map((v, i) => `${(i / Math.max(values.length - 1, 1)) * 100},${30 - ((v - low) / span) * 28 - 1}`).join(" ");
}

export function Sensors({ rows }: { rows: TelemetryRow[] }) {
  if (rows.length === 0) {
    return (
      <section className="card" aria-labelledby="sensors-title">
        <h2 id="sensors-title">Sensors & air</h2>
        <p className="empty">No readings yet: they arrive every 2 s once a robot is online.</p>
      </section>
    );
  }
  return (
    <section className="card" aria-labelledby="sensors-title">
      <h2 id="sensors-title">Sensors & air</h2>
      <div className="sensors">
        {SENSORS.map(({ key, label, unit, digits }) => {
          const values = rows.map((row) => row[key]).filter((v): v is number => typeof v === "number");
          const latest = values.at(-1);
          return (
            <div className="sensor" key={key}>
              <div className="small muted">{label}</div>
              <div className="value">{latest === undefined ? "–" : `${latest.toFixed(digits)} ${unit}`}</div>
              {values.length > 1 && (
                <svg viewBox="0 0 100 30" preserveAspectRatio="none" role="img" aria-label={`${label}, last ${values.length} readings`}>
                  <polyline points={sparkPoints(values)} />
                </svg>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
}
