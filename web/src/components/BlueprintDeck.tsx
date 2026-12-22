/**
 * One level of the robot as a top-view drawing (the front is at the top, the robot's left on the left of the page).
 * Millimetres are the SVG's own units, so a part's size on the page is its real size to scale: the plate is 135 mm
 * across. The plate, posts, wheels and casters are context; the numbered parts are buttons (click or Enter), and the
 * selected one is outlined in the ember. A part not bought yet has a dashed outline.
 *
 * Why x and y swap: the blueprint data uses the robot's frame (X forward, Y left), and the page's "up" is forward,
 * so a point (x, y) is drawn at (svgX = -y, svgY = -x).
 *
 * Data flow: state/blueprint.ts (places) + the page's selection ──▶ this drawing ──onSelect──▶ pages/Build.tsx
 */
import { BLUEPRINT, numberOf, rectOf, type Placed, type View, type Xy } from "../state/blueprint";

const PLATE_R = 67.5;
const POSTS: readonly Xy[] = [[41, 41], [41, -41], [-41, 41], [-41, -41]];
const CASTERS: readonly Xy[] = [[50, 0], [-50, 0]];
const WHEEL_SIZE: Xy = [65, 26];
const WHEEL_Y = 58;
const MIN_LABEL_WIDTH = 20; // mm: a label fits only in a part at least this wide on the page

interface Props {
  view: View;
  selectedId: string;
  onSelect: (part: Placed) => void;
}

export function BlueprintDeck({ view, selectedId, onSelect }: Props) {
  return (
    <svg className="blueprint-svg" viewBox="-80 -122 160 198" role="group" aria-label={`Top view of the robot, ${view} level`}>
      <Context view={view} />
      {BLUEPRINT.filter((part) => part.view === view).map((part) => (
        <PartShape key={part.id} part={part} selected={part.id === selectedId} onSelect={onSelect} />
      ))}
      <text className="bp-front" x="0" y="-114" textAnchor="middle">FRONT</text>
    </svg>
  );
}

/** The plate, its four posts, and (under the base) the wheels and casters. */
function Context({ view }: { view: View }) {
  return (
    <g className="bp-context" aria-hidden="true">
      {view === "under" && [WHEEL_Y, -WHEEL_Y].map((y) => <rect key={y} className="bp-wheel" rx="3" {...rectOf([0, y], WHEEL_SIZE)} />)}
      <circle className={view === "under" ? "bp-plate dashed" : "bp-plate"} r={PLATE_R} />
      {POSTS.map(([x, y]) => <circle key={`${x}${y}`} className="bp-post" cx={-y} cy={-x} r="2.8" />)}
      {view === "under" && CASTERS.map(([x, y]) => <circle key={x} className="bp-caster" cx={-y} cy={-x} r="6" />)}
    </g>
  );
}

function PartShape({ part, selected, onSelect }: { part: Placed; selected: boolean; onSelect: (part: Placed) => void }) {
  const number = numberOf(part.id);
  const press = (event: React.KeyboardEvent) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      onSelect(part);
    }
  };
  return (
    <g className={`bp-part${selected ? " selected" : ""}${part.planned ? " planned" : ""}`} role="button" tabIndex={0}
       aria-pressed={selected} aria-label={`${number}. ${part.name}`} onClick={() => onSelect(part)} onKeyDown={press}>
      {part.at.map(([x, y]) => {
        const box = rectOf([x, y], part.size);
        return (
          <g key={`${x}${y}`}>
            <rect className="bp-box" rx="1.5" {...box} />
            {part.size[1] >= MIN_LABEL_WIDTH && <text className="bp-label" x={box.x + box.width / 2} y={box.y + box.height / 2 + 1.6} textAnchor="middle">{part.short}</text>}
            <circle className="bp-badge" cx={box.x} cy={box.y} r="4.6" />
            <text className="bp-number" x={box.x} y={box.y + 1.9} textAnchor="middle">{number}</text>
          </g>
        );
      })}
    </g>
  );
}
