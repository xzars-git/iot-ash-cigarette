/**
 * The Build guide: a blueprint and a tutorial for putting the robot together. Two ways to look at the same robot: a
 * top-view DRAWING to scale (one level at a time: under the base, lower deck, upper deck) or a 3D view you can turn and
 * pull apart. Every part is numbered the same in both. Click a part, in the picture or in the list, and the card beside it
 * says where it goes, how to fit it and which wires it has. Under it: one pin table for the whole robot. The list is in
 * the order to fit the parts.
 *
 * The state is the selected part and the way of looking. In the drawing, the level on show is the level the selected part
 * is on, so the drawing and the card can never disagree: choosing a level selects its first part.
 *
 * The page needs no server: the facts are in state/blueprint.ts and state/blueprint3d.ts (the first is checked by its test
 * against docs/pin-map.md).
 *
 * Data flow: state/blueprint*.ts ──▶ BlueprintDeck or BlueprintScene (picture) + PartCard (words) + PinTable ──▶ this page
 */
import { lazy, Suspense, useState } from "react";
import { BlueprintDeck } from "../components/BlueprintDeck";
import { PartCard } from "../components/PartCard";
import { PinTable } from "../components/PinTable";
import { BLUEPRINT, VIEWS, type View } from "../state/blueprint";
import "./build.css";

const BlueprintScene = lazy(() => import("../components/BlueprintScene")); // three.js is big: only when 3D is chosen

type Mode = "drawing" | "3d";
const firstOn = (view: View) => BLUEPRINT.find((part) => part.view === view) ?? BLUEPRINT[0];

export default function Build() {
  const [selected, select] = useState(BLUEPRINT[0]);
  const [mode, setMode] = useState<Mode>("drawing");
  const [explode, setExplode] = useState(0.35);
  const [showWires, setShowWires] = useState(true);
  const level = VIEWS.find((candidate) => candidate.value === selected.view);

  return (
    <div className="build-page">
      <header className="records-head">
        <h2>Build guide</h2>
        <p>Where every part goes on the robot, in the order to fit it. The drawing is to scale: the round plate is 135 mm across.</p>
      </header>
      <div className="build-controls">
        <div className="source" role="group" aria-label="How to look at the robot">
          <button aria-pressed={mode === "drawing"} onClick={() => setMode("drawing")}>Drawing</button>
          <button aria-pressed={mode === "3d"} onClick={() => setMode("3d")}>3D</button>
        </div>
        {mode === "drawing" ? (
          <div className="source" role="group" aria-label="Level of the robot">
            {VIEWS.map(({ value, label }) => (
              <button key={value} aria-pressed={selected.view === value} onClick={() => select(firstOn(value))}>{label}</button>
            ))}
          </div>
        ) : (
          <div className="build-3d-controls">
            <label className="pull-apart">Pull apart
              <input type="range" min="0" max="1" step="0.01" value={explode} onChange={(event) => setExplode(Number(event.target.value))} />
            </label>
            <label className="pull-apart"><input type="checkbox" checked={showWires} onChange={(event) => setShowWires(event.target.checked)} />Show wires</label>
          </div>
        )}
      </div>
      <div className="build-main">
        <figure className="blueprint">
          {mode === "drawing" ? (
            <BlueprintDeck view={selected.view} selectedId={selected.id} onSelect={select} />
          ) : (
            <div className="blueprint-3d" role="img" aria-label="3D model of the robot. Pick a part from the list to select it.">
              <Suspense fallback={<div className="loading" role="status">Loading the 3D view</div>}>
                <BlueprintScene selectedId={selected.id} explode={explode} showWires={showWires} onSelect={select} />
              </Suspense>
            </div>
          )}
          <figcaption className="note">
            {mode === "drawing" ? `${level?.note} ` : "Drag to turn, scroll to zoom, click a part or a wire to select it. "}
            Sizes are the usual ones for these modules: measure yours before you drill.
          </figcaption>
        </figure>
        <div className="build-side">
          <PartCard part={selected} level={level?.label ?? selected.view} />
          <ol className="build-steps" aria-label="Parts in the order to fit them">
            {BLUEPRINT.map((part) => (
              <li key={part.id}>
                <button aria-pressed={part.id === selected.id} onClick={() => select(part)}>
                  <span>{part.name}</span>
                  {part.planned && <span className="tag-planned">to buy</span>}
                </button>
              </li>
            ))}
          </ol>
        </div>
      </div>
      <section aria-labelledby="build-pins-title">
        <h3 id="build-pins-title" className="records-sub">All the wires on one sheet</h3>
        <PinTable />
        <p className="note">Everything shares one ground. Power the motors, the servo and the MQ-135 from the 5 V rail; the I2C modules, the edge sensors and the wheel sensors from 3V3. Wire one group at a time and test it before the next.</p>
      </section>
    </div>
  );
}
