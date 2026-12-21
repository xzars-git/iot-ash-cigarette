/**
 * The node's alerts as a timeline: the newest first, each with a marker in the colour of what happened (the gas alarm red, a broken part
 * yellow, going offline grey, a replay ready ember), so a run of alerts reads at a glance. The kind comes from the words (state/node.alertKind).
 *
 * Data flow: LiveState.alerts (filtered to this node by the page) ──▶ this list
 */
import type { Alert } from "../api/types";
import { clock } from "../state/format";
import { alertKind } from "../state/node";

export function NodeAlerts({ alerts }: { alerts: Alert[] }) {
  if (alerts.length === 0) return <p className="empty">Nothing has gone wrong.</p>;
  return (
    <ol className="timeline" aria-label="Alerts, newest first">
      {alerts.map((alert) => (
        <li key={alert.id} className={`kind-${alertKind(alert.text)}`}>
          <i className="marker" aria-hidden="true" />
          <time className="num">{clock(alert.ts)}</time>
          <span>{alert.text}</span>
        </li>
      ))}
    </ol>
  );
}
