/**
 * The Deck page: the project as a presentation for an interview, in build order, one decision per slide
 * (content: deck/slides.ts). Left: the claim, the sentence to say, and each choice with what it beat and why.
 * Right: the figure: the robot in 3D on the few slides where seeing it helps, otherwise the measured numbers or the
 * pipeline, or a real picture (the dataset, the model's answers, the lens calibration). Arrow keys, Page Up/Down, Home/End or the bar at the bottom move through it; the slide is in the URL
 * (#deck/4), so a reload or a shared link opens the same slide. Loaded lazily by App.tsx (it carries three.js).
 *
 * Data flow: URL hash ──▶ index ──▶ SLIDES[index] ──▶ slide text + DeckModel (its Shot) + facts / flow
 */
import { useCallback, useEffect, useState } from "react";
import "../deck/deck.css";
import { DeckModel } from "../deck/DeckModel";
import { TrainingChart } from "../deck/TrainingChart";
import { SLIDES, type Slide } from "../deck/slides";

const indexFromHash = () => {
  const number = Number(window.location.hash.split("/")[1]);
  return Number.isInteger(number) && number >= 1 && number <= SLIDES.length ? number - 1 : 0;
};

const pad = (n: number) => String(n).padStart(2, "0");

export default function Deck() {
  const [index, setIndex] = useState(indexFromHash);
  const move = useCallback((pick: (current: number) => number) => setIndex((current) => {
    const next = Math.min(Math.max(pick(current), 0), SLIDES.length - 1);
    // replace, not push: Back leaves the deck instead of stepping through every slide (idempotent, so safe if
    // React runs this updater twice)
    window.history.replaceState(null, "", `#deck/${next + 1}`);
    return next;
  }), []);

  useEffect(() => {
    const keys: Record<string, (i: number) => number> = {
      ArrowRight: (i) => i + 1, PageDown: (i) => i + 1, ArrowLeft: (i) => i - 1, PageUp: (i) => i - 1,
      Home: () => 0, End: () => SLIDES.length - 1,
    };
    const onKey = (event: KeyboardEvent) => {
      if (!keys[event.key] || event.altKey || event.ctrlKey || event.metaKey) return;
      event.preventDefault();
      move(keys[event.key]);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [move]);

  const slide = SLIDES[index];
  return (
    <div className="deck">
      <article className="slide" key={slide.id} aria-roledescription="slide" aria-label={`${index + 1} of ${SLIDES.length}`}>
        <p className="slide-count num">{pad(index + 1)} / {pad(SLIDES.length)}</p>
        <h2>{slide.title}</h2>
        <p className="lead">{slide.lead}</p>
        {slide.choices && <Choices slide={slide} />}
      </article>
      <figure className={slide.shot ? "slide-figure with-model" : "slide-figure"}>
        <DeckModel shot={slide.shot} />
        <Evidence slide={slide} key={slide.id} />
      </figure>
      <nav className="deck-nav" aria-label="Slides">
        <button className="link" onClick={() => move((i) => i - 1)} disabled={index === 0}>Back</button>
        <ol>
          {SLIDES.map((item, i) => (
            <li key={item.id}>
              <button className={i === index ? "now" : i < index ? "seen" : undefined} onClick={() => move(() => i)}
                aria-label={`${i + 1}: ${item.title}`} aria-current={i === index ? "step" : undefined} />
            </li>
          ))}
        </ol>
        <button className="link" onClick={() => move((i) => i + 1)} disabled={index === SLIDES.length - 1}>Next</button>
      </nav>
    </div>
  );
}

/** Each decision: what was picked, what it beat, why. A definition list: the pick is the term, the reason its answer. */
function Choices({ slide }: { slide: Slide }) {
  return (
    <dl className="choices">
      {slide.choices!.map((choice) => (
        <div key={choice.pick}>
          <dt>{choice.pick}{choice.over && <span> over {choice.over}</span>}</dt>
          <dd>{choice.why}</dd>
        </div>
      ))}
    </dl>
  );
}

/** The slide's proof: a real picture from the project, the training curve, the pipeline, the measured numbers. */
function Evidence({ slide }: { slide: Slide }) {
  if (!slide.facts && !slide.flow && !slide.picture && !slide.chart) return null;
  return (
    <div className="evidence">
      {slide.picture && (
        <figure className="picture">
          <img src={slide.picture.src} alt={slide.picture.alt} />
          <figcaption>{slide.picture.caption}</figcaption>
        </figure>
      )}
      {slide.chart && <TrainingChart />}
      {slide.flow && (
        <ol className="flow" aria-label="Pipeline">
          {slide.flow.map((step, i) => <li key={`${step}-${i}`}>{step}</li>)}
        </ol>
      )}
      {slide.facts && (
        <dl className="facts-big">
          {slide.facts.map((fact) => (
            <div key={fact.label}><dt>{fact.label}</dt><dd className="num">{fact.value}</dd></div>
          ))}
        </dl>
      )}
    </div>
  );
}
