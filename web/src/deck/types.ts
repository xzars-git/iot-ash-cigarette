/**
 * The shape of an interview deck slide, shared by the content (deck/slides.ts, deck/fields.ts) and the pages that
 * draw it (pages/Deck.tsx, deck/Evidence.tsx, deck/DeckModel.tsx). Kept apart from the content so the two content
 * files do not import each other.
 */
export type Vec3 = [number, number, number];

/** A 3D view of the robot model: where the camera stands and looks (world units, 1 = 10 cm, robot at the origin). */
export interface Shot {
  position: Vec3;
  target: Vec3;
  sweep?: boolean; // the arm runs its stroke
  xray?: boolean; // numbered callouts on the parts
}

export interface Choice {
  pick: string;
  over?: string; // the option it beat
  why: string;
}

/** A real picture from the project (built by ml/tools/deck_figures.py into public/deck/). */
export interface Picture {
  src: string;
  alt: string;
  caption: string;
}

/** One try that did not work at first: what I did, what the number or the screen showed, what I changed. */
export interface Attempt {
  tried: string;
  saw: string;
  changed: string;
}

export interface Slide {
  id: string;
  title: string; // the claim, in one line
  lead: string; // the one sentence to say first
  choices?: Choice[];
  facts?: { value: string; label: string }[]; // measured, not hoped
  flow?: string[]; // a pipeline, drawn left to right
  loop?: string; // the flow repeats: what sends it back to the start
  attempts?: Attempt[]; // the right-hand figure: tries that failed first
  bars?: { value: number; label: string }[]; // a before / after comparison, drawn to scale
  table?: { head: string[]; rows: string[][] }; // a comparison or a system-design sheet, first column = row name
  picture?: Picture;
  chart?: boolean; // the model's val scores per epoch (deck/training.json)
  shot?: Shot;
}

/** True when the slide has something for the right-hand figure besides the 3D robot (what deck/Evidence.tsx draws). */
export const hasEvidence = (slide: Slide) =>
  Boolean(slide.picture || slide.chart || slide.flow || slide.bars || slide.table || slide.attempts || slide.facts);
