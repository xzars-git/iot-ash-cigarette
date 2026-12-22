# Ash Sweeper web app: design

Written with the `/awwwards` method (brief, concept, system), adapted to a control app: it is a tool used
during a job, not a scroll story, so usability outweighs spectacle.

## Brief

- **Subject:** a desk robot that sweeps cigarette ash, steered by a PC that watches the desk through a webcam.
  The robot is not built yet; the server simulates it with the real mission logic.
- **Audience:** the owner while testing, then people the owner shows it to (a portfolio piece).
- **Job of the app:** show at a glance what the robot is doing on the real desk, start or stop a job, and
  explain how the system works when someone asks.
- **Owner feedback that drives this redesign:** the live video must be the biggest thing; the virtual robot
  must clean the ash *inside* the webcam picture; the old layout (many small cards) was uncomfortable.

## Concept

Three candidates, from different territories:

| | A. Measured from a sheet of paper (material) | B. The ashtray (place) | C. Mission control tape (process) |
|---|---|---|---|
| Idea | Every number in the app is a distance from the paper marker: the desk is a measured drawing laid over the live video | The UI is an ashtray seen from above: ash grey, one ember glow where something burns (is active) | A job is a printed tape that scrolls: each step a punched line |
| Anchor | The server really measures ash in cm from a printed ArUco marker | The robot exists because of cigarette ash | The mission is a state machine that logs every step |
| Signature | The 5 cm grid and dimension lines projected onto the real desk, the 3D robot driving on it to the real ash | Ember glow trailing the robot | Tape printing live |
| Originality / fit / feasibility / portability | 4 / 5 / 4 / 1 | 3 / 4 / 5 / 3 | 3 / 3 / 4 / 4 |

**Picked A**, with B's ember as the single accent: the measuring is what this system actually does, and
nothing else uses a paper marker as the origin of the world.

```
Idea:        The desk is a measured drawing: everything is in centimetres from the paper marker.
Metaphor:    a technical drawing (grid, origin, dimension lines) laid over a live camera.
Signature:   the AR layer: the 5 cm grid on the real desk, a dimension line "23.6 cm" from robot to ash,
             the 3D robot driving there and sweeping; a ring pulses out of the marker at every measurement.
Emotion:     calm precision: you see the real desk, and the machine's reasoning drawn on it.
Motion verb: measure, then move: a dimension line draws out first, the robot follows it.
Screenshot:  the live webcam with the grid, the robot mid-turn and the ember dimension line to the ash.
```

## System

**Second pass (2026-12-20, owner: "still AI slop, make it clean and elegant").** The first pass was the
skill's own listed tell, near-black plus one hot accent, with a card per thing and mono on every small label.
The concept stays (the desk is a measured drawing); the sheet is now literally a drawing sheet: light paper,
graphite ink, hairlines instead of boxes. References looked at: engineering drawing conventions (title block
in the corner, dimension lines, hairline cells) and the navy-and-cyan "blueprint" UI kits, rejected as their own
template.

**Palette** (one committed light theme; captions over the picture sit on a dark scrim):

| Role | Hex | Source |
|---|---|---|
| paper | `#f4f4f1` | copy paper, neutral (not cream) |
| paper-deep | `#e9e9e4` | a recess: the picture frame, the 3D world |
| ink | `#141413` | graphite |
| muted | `#5e5e59` | pencil, 6.0:1 on paper |
| line | `#d6d6cf` | hairline |
| accent | `#d9530e` (text `#a63f08`) | the ember: only what is live or acting (live dot, current step, packets) |
| bad / ok | `#b3261e` / `#1c7240` | Stop, failures / a job that cleaned |

**Type:** *Supreme* (Fontshare) for words, *Martian Mono* (Google) only for measured values (cm, degrees,
volts, clock times), never for labels. Self-hosted in `public/fonts` (the app often runs on a LAN without
internet). Scale: phase `clamp(2.4rem, 1.4rem + 2.2vw, 3.4rem)` at -0.045em; Records title 2 to 3rem; body 16px;
captions 13px.

**Grid:** Live is two columns: the picture `1fr`, the rail `clamp(320px, 26vw, 400px)` behind one vertical
hairline; one viewport tall, the rail scrolls inside. The health and sensors line is the picture's caption:
exactly as wide as the picture, right under it. Records is one 1120px column. Gutter 20px.

**Shape:** radius 4px everywhere; no cards, no shadows: sections are split by hairlines, titles sit on a
full-ink rule.

**Action:** one solid button at a time, following the state: Clean now (ink) while idle, Stop (red) during a job.
Reset demo is a quiet text link. Hover draws a dimension line across the foot of the button; the nav underline
draws out the same way.

**Motion:** one ease `cubic-bezier(.2,.7,.2,1)`, 160 to 320ms in the DOM; 3D motion on the R3F frame clock. No
GSAP or Lenis: there is no scroll story. At rest the live dot breathes. Reduced motion: transitions and the
breathing off, the robot jumps to its pose.

**Composition:**
```
Live (desktop)                                          Live (phone)
┌───────────────────────────────────┬──────────────┐    ┌──────────────┐
│                                   │ Driving      │    │ picture      │
│  picture + AR layer               │ reason       │    │ health line  │
│  (corners: source, sim, nearest)  │ ─ ─ ─ steps  │    │ sensors      │
│                                   │ [   Stop   ] │    ├──────────────┤
│ ● Server ● Broker ● Vision ● sim-1│ 23.6  -133 4.10   │ phase, robot │
│ Battery ⟋  Temp ⟋  Humidity ⟋ Air │ Steps …      │    │ steps        │
└───────────────────────────────────┴──────────────┘    │ [  Stop  ]   │ fixed
                                                         └──────────────┘
Records:  Cleaning jobs ............ 3 jobs · 5 of 6 ash spots cleaned
          ═════════════════════════════════════════════
          [before photo]  Cleaned all 3 ash spots        Job 3  14:02:11
          ─────────────────────────────────────────────
          Alerts ═══════ time  text
How it works: the 3D world on paper-deep (left), the explanation column (right).
```

**Genericness test:** a generic model would make a dark card dashboard with a video tile and a
key-value list. Changed: light drawing sheet, no cards anywhere, one action that follows the state, the
robot as three dimensions, the health line as the picture's caption, the job history as an index.

## Sensor node page (2026-12-21, owner: "make the UI better, use /awwwards")

```
Idea:        The page is the board's own light. One CSS variable, --lamp, carries the LED's colour.
Metaphor:    A lamp on the drawing sheet. The sheet stays paper and graphite; only the lamp has colour.
Signature:   The lens in the hero: white, yellow, blue, purple in turn (4 s) when all is well,
             red blinking at a gas alarm, a part's colour blinking for a fault, grey when offline.
Emotion:     "I can tell from across the room whether the board is fine."
Motion verb: glide (the colour moves to the next one), never flash faster than 2 Hz.
Screenshot:  the hero with the lens, the sentence, a big gas number and the three parts.
```

**One driver:** `--lamp` (registered with `@property` so the cycle glides) is set once on `.node-hero` by `lampClass(state)`.
The lens, the top rule, the number's dot, the part dots' legend and the chart's newest point all read it, so they always agree.
`--lamp-ink` mixes it with graphite, so the white state is still visible on paper.

**Layout:** hero (lens left, sentence + number + parts right), then the strip chart full width, then two columns: alert timeline and gas replays.
Under 960px everything stacks. Checked at 390px: no horizontal overflow, tap targets 40px or more.

**Chart:** a strip chart on hairlines: the line, a faint area, an ember rule at each gas alarm, three y labels, crosshair on hover or arrow keys.
Max 240 points, each the highest reading of its bucket, so a spike is never averaged away.

**Reduced motion:** no animation; `--lamp` is one still colour per state, and the sentence says the rest.

## Build guide page (2026-12-22)

A drawing-board page, same sheet as the rest: the plate, posts and wheels are hairlines, parts are graphite outlines with a number badge, and the ember marks only the part you picked (dashed outline = not bought yet). Top view, front is up, drawn in millimetres so it is to scale. Positions come from the 3D model (`models/robot`), so the two agree.

The Build guide also has a 3D view, made from numbers in `src/state/blueprint3d.ts` (height, colour, small details per part) instead of a model file, so the owner can edit it by hand. It draws only when something changes (a still view costs the GPU nothing), and the "pull apart" slider lifts each level to show what sits on which plate.
