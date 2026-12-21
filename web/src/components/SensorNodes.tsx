/**
 * The "Sensor nodes" section on Records: for each sensor node that has sent a status report, one line saying when it reported and
 * how each part is (gas sensor, camera, Wi-Fi). A node reports when it starts, when a part changes, and once an hour while all is
 * quiet, so an old report is normal and a part marked NOT working is the thing to look at. Nothing is shown without a report.
 *
 * Data flow: /api/status robots[].health (via useLive) ──▶ state/health.healthLine ──▶ this list
 */
import type { Robot } from "../api/types";
import { healthLine, healthOk } from "../state/health";

export function SensorNodes({ robots }: { robots: Robot[] }) {
  const nodes = robots.filter((robot) => robot.health !== null);
  if (nodes.length === 0) return null;
  return (
    <section aria-labelledby="nodes-title">
      <h2 id="nodes-title" className="records-sub">Sensor nodes</h2>
      <ul className="lines">
        {nodes.map(({ id, health, online }) => (
          <li key={id}>
            <span className={`outcome ${health && healthOk(health) && online ? "ok" : "bad"}`}>{online ? "online" : "offline"}</span>
            <span>{health && healthLine(id, health)}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
