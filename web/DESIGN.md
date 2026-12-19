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

**Palette** (one committed dark theme: a video tool reads best on dark, and the webcam picture carries colour):

| Role | Hex | Source |
|---|---|---|
| ground | `#0f0e0d` | charcoal, the ashtray |
| surface | `#191715` | a step up for the rail |
| ink | `#ede7dd` | the paper marker, slightly warm |
| muted | `#a0978d` | ash grey (AA on ground: 6.9:1) |
| line | `#2c2825` | pencil hairline |
| accent | `#ff8a3d` | the ember: only for what is live or acting (robot, packets, current phase, primary button) |
| bad | `#f06a5f` | stop, aborted |

This is near the "dark + one hot accent" default on purpose: the ember is the subject's own colour, and it is
used only for meaning, never decoration.

**Type:** *Supreme* (Fontshare) for everything, *Martian Mono* (Google) only for measured values
(cm, degrees, volts, clock times), so numbers read like dimensions on a drawing. Self-hosted in `public/fonts`
(the app often runs on a LAN without internet).
Scale: phase name `clamp(2rem, 1.2rem + 2.4vw, 3.25rem)` at -0.03em; rail titles 0.8125rem; body 0.9375 to 1rem.

**Grid:** the Live page is two columns: video `1fr`, rail `minmax(320px, 380px)`; one viewport tall on desktop,
no page scroll; the rail scrolls inside. Gutter 16 px. Phones: video on top, the rail below, the two buttons
in a bar fixed to the bottom.

**Shape:** radius 6 px on controls, 10 px on the video frame; no card stacks: the rail is one surface split by
hairlines.

**Motion:** one ease `cubic-bezier(.2,.7,.2,1)`, 160 to 320 ms in the DOM; 3D motion on the R3F frame clock.
No GSAP or Lenis: there is no scroll story, and the 3D layer already has its clock. Reduced motion: the
measurement ring and packet flights are off, the robot jumps to its pose.

**Composition:**
```
Live (desktop)                                         Live (phone)
┌──────────────────────────────────┬──────────┐        ┌──────────────┐
│ webcam + AR layer (16:9)         │ PHASE    │        │ webcam + AR  │
│  corners: camera fps, sim badge  │ reason   │        ├──────────────┤
│  bottom: target 23.6 cm · -133°  │ [Clean]  │        │ phase, robot │
│                                  │ [Stop]   │        │ timeline     │
├──────────────────────────────────┤ robot    │        ├──────────────┤
│ sensors strip: 4 sparklines      │ timeline │        │ [Clean][Stop]│ fixed
└──────────────────────────────────┴──────────┘        └──────────────┘
How it works: the 3D system world (left, large) + the explanation of the zoomed part (right column).
Records: health line, jobs, alerts.
```

**Genericness test:** a generic model would make a card dashboard with a video tile. Changed: no card grid on
Live (one video, one rail), values set like dimensions (mono, units), the AR layer is the page's centre.
