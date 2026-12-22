/**
 * The Build guide: a blueprint and a tutorial for putting the robot together. A top-view drawing of one level at a time
 * (under the base, lower deck, upper deck) with every part numbered to scale; click a part, in the drawing or in the
 * list, and the card beside it says where it goes, how to fit it and which wires it has. Under the drawing: one pin table
 * for the whole robot. The list is in the order to fit the parts.
 *
 * The one piece of state is the selected part. The level on show is the level that part is on, so the drawing and the
 * card can never disagree: choosing a level selects its first part.
 *
 * The page needs no server: the facts are in state/blueprint.ts (checked by its test against docs/pin-map.md).
 *
 * Data flow: state/blueprint.ts ──▶ BlueprintDeck (picture) + PartCard (words) + PinTable ──▶ this page (selection)
 */
import { useState } from "react";
import { BlueprintDeck } from "../components/BlueprintDeck";
import { PartCard } from "../components/PartCard";
import { PinTable } from "../components/PinTable";
import { BLUEPRINT, VIEWS, type View } from "../state/blueprint";
import "./build.css";

const firstOn = (view: View) => BLUEPRINT.find((part) => part.view === view) ?? BLUEPRINT[0];

export default function Build() {
  const [selected, select] = useState(BLUEPRINT[0]);
  const level = VIEWS.find((candidate) => candidate.value === selected.view);

  return (
    <div className="build-page">
      <header className="records-head">
        <h2>Build guide</h2>
        <p>Where every part goes on the robot, in the order to fit it. The drawing is to scale: the round plate is 135 mm across.</p>
      </header>
      <div className="source" role="group" aria-label="Level of the robot">
        {VIEWS.map(({ value, label }) => (
          <button key={value} aria-pressed={selected.view === value} onClick={() => select(firstOn(value))}>{label}</button>
        ))}
      </div>
      <div className="build-main">
        <figure className="blueprint">
          <BlueprintDeck view={selected.view} selectedId={selected.id} onSelect={select} />
          <figcaption className="note">{level?.note} Sizes are the usual ones for these modules: measure yours before you drill.</figcaption>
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
