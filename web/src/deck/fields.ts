/**
 * The deck's second part: what each engineering field taught me, and the tries that did not work the first time.
 * Each slide pairs the lessons (left) with the field's own architecture as a component flow and the attempts
 * (right figure): what I tried, what the number or the screen showed, what I changed. They are the moments where checking the real result, not the first answer, decided the
 * design. Every attempt is written down in docs/progress-log.md (its Drift lines); update them together.
 *
 * Cloud is a plan, not done: the server still runs on my PC. That slide says so, and lists what I already see has
 * to change. Imported by deck/slides.ts, which puts these after the build story.
 */
import type { Slide } from "./types";

export const FIELDS: Slide[] = [
  {
    id: "ai", title: "AI and computer vision: the data lied before the model did",
    lead: "Training was never the hard part. Every real gain came from noticing where the data or the measurement " +
      "did not match the robot's job.",
    choices: [
      { pick: "Score what the robot needs", over: "mAP alone", why: "mAP hid the real question, so I added robot " +
        "scores: ash patches found, photos found, false alarms on clean desks." },
      { pick: "Trust the curve, not the hope", why: "When the threshold sweep came back flat, I stopped tuning and " +
        "went back to collecting photos from the real webcam." },
    ],
    flow: ["Webcam 1080p", "YOLO11n-seg masks", "Centre of each patch", "ArUco pose", "Desk point in cm"],
    attempts: [
      { tried: "A bigger model (s-seg) and synthetic copy-paste photos", saw: "Neither beat the small n-seg model " +
        "on the test set", changed: "Kept the smallest model and spent the time on real data." },
      { tried: "Run 2 on the live webcam", saw: "Precision 0.93, but recall 0.27: it missed most real ash",
        changed: "One live session, split by day into train / val / test: run 5 found 54 of 91 patches, up from 26." },
      { tried: "Lowering the confidence threshold to 0.05", saw: "Recall barely moved: missed ash gets no prediction " +
        "at all", changed: "Kept 0.25 and treated recall as a data problem." },
      { tried: "Lens calibration from phone photos", saw: "0.44 px, but it calibrated the phone's lens, not the " +
        "webcam's", changed: "The calibration mode forces the webcam at 1080p: 93 photos, 0.46 px." },
    ],
  },
  {
    id: "iot", title: "IoT: the hardware is never the ideal on paper",
    lead: "Before the robot exists, every physical assumption is a risk. The simulation and the datasheets caught " +
      "the wrong ones early.",
    choices: [
      { pick: "Signs and units in the contract", why: "turn_deg > 0 means left, and dist_cm may be 0 (turn in " +
        "place). It is written in contracts/asyncapi.yaml, so the firmware and the server cannot disagree." },
      { pick: "Leave a calibration knob", why: "Sizes are the seller's figures. The stop distance and the arm's " +
        "stroke are constants I can tune once the kit is measured." },
    ],
    flow: ["ESP32-S3 (firmware planned)", "Safety (edge, link)", "Motion (gyro, DRV8833)", "Arm servo", "Telemetry"],
    attempts: [
      { tried: "Stopping 5 cm from the ash", saw: "In the simulation the robot drove over the ash and swept under " +
        "itself", changed: "Measured where the dustpan really is: stop with the ash 12 cm ahead of the turning centre." },
      { tried: "Deep sleep to save battery", saw: "A sleeping ESP32 cannot hear MQTT, so Clean now would never arrive",
        changed: "Light sleep with Wi-Fi power save; deep sleep only if the INA219 shows the battery drains too fast." },
      { tried: "A broom swinging in from the side", saw: "It needs room beside the robot and pushes ash back on the " +
        "return", changed: "A front arm with a hinged one-way flap: still one servo." },
      { tried: "Camera index 0", saw: "It was the OBS Virtual Camera, and its still picture passed the fps check",
        changed: "Pick the webcam by name, and count only frames that change." },
    ],
  },
  {
    id: "backend", title: "Backend: the bugs lived between the parts",
    lead: "Unit tests proved the logic. Running the whole chain end to end found the bugs that sat between the " +
      "server, the broker and the robot.",
    choices: [
      { pick: "Pure core, thin edges", why: "The mission is step(state, event); everything with I/O sits around it. " +
        "Most bugs were at the edges, so that is where the end-to-end runs look." },
      { pick: "Every bug becomes a test", why: "Each fix on the right got a test, so it cannot come back quietly." },
    ],
    flow: ["Camera thread", "Vision service", "Mission step()", "MQTT link", "SQLite + REST / WebSocket"],
    attempts: [
      { tried: "Subscribing to ashbot/+/online", saw: "The server's own online message matched, so \"server\" was " +
        "stored as a robot", changed: "The server filters itself out, and a test covers it." },
      { tried: "Ctrl-C as a power-loss test", saw: "A clean MQTT disconnect cancels the last will, so the test " +
        "proved nothing", changed: "The fake robot now exits hard, like a pulled battery." },
      { tried: "set ASH_SIM=1 && python -m ashserver in cmd", saw: "cmd kept a trailing space, so the simulation " +
        "stayed off", changed: "Settings are trimmed, and a preflight checklist checks everything before a run." },
      { tried: "Skip a target that failed twice", saw: "Skipping needs to know it is the same spot on the desk, " +
        "which only the simulation knows", changed: "Abort after 2 failed steps in a row: a rule the real robot can follow." },
    ],
  },
  {
    id: "frontend", title: "Frontend: look at it before calling it done",
    lead: "Tests passed while the page was still wrong. Clicking through it and measuring it on a weak laptop " +
      "found the rest.",
    choices: [
      { pick: "Measure the GPU, not the code", why: "On an old laptop, draw calls decide the frame rate: merging " +
        "the model by material took the robot from 206 to 31." },
      { pick: "Screenshots at two widths", why: "Every change is checked at 800 px and 375 px, which caught " +
        "layout bugs the tests could not see." },
    ],
    flow: ["REST at start", "WebSocket events", "Pure reducer", "React pages", "three.js AR on the webcam"],
    attempts: [
      { tried: "A clickable 3D How it works page", saw: "Labels and the glass PC case caught clicks meant for " +
        "the parts", changed: "Click-through labels, and an invisible hit ball on small parts." },
      { tried: "A studio light map meant to render once", saw: "It redrew about 10 times a second, on every live " +
        "event", changed: "Memoised it; the Live view got faster too." },
      { tried: "Props taken out of one 3D file", saw: "They lost their parent's scale and showed 10× too big",
        changed: "Each prop gets its scale back." },
      { tried: "A dark dashboard of cards", saw: "It looked like every other generated dashboard", changed: "A light " +
        "drawing sheet: one action button, hairlines, no cards." },
    ],
  },
  {
    id: "cloud", title: "Cloud: next, the server on AWS",
    lead: "Not built yet: today the server runs on my PC. Moving it to AWS turns a LAN project into a cloud one, " +
      "and I can already see what has to change.",
    choices: [
      { pick: "Where does vision run?", why: "The webcam is on my desk. Streaming 1080p video to AWS costs upload " +
        "and delay; running YOLO next to the webcam and sending only the measurements is a few hundred bytes." },
      { pick: "Secure the broker", why: "Port 1883 is plain text. On the internet, MQTT needs TLS (8883) and a " +
        "login per client, and the API needs the token that already exists (ASH_API_TOKEN)." },
      { pick: "Start small", why: "One small instance for FastAPI and Mosquitto. SQLite stays until more than one " +
        "robot writes to it." },
    ],
    flow: ["Desk: webcam + YOLO", "MQTT over TLS", "AWS: server + broker", "Robot and browser"],
  },
  {
    id: "next", title: "What I learned, and what is next",
    lead: "Measure first, then decide. I built this with an AI pair: it writes code fast, but the calls on the " +
      "five field slides came from checking real numbers against the plan.",
    choices: [
      { pick: "Write down the drift", why: "Every step has a plan, the actual result and why they differ, in a " +
        "progress log. That is how the wrong assumptions were caught." },
      { pick: "Next", why: "Build the robot, write the FreeRTOS firmware (safety, motion, comms and sensors as " +
        "separate tasks), collect more live data for recall, then move the server to AWS." },
    ],
    facts: [
      { value: "AI", label: "data beats tuning" },
      { value: "IoT", label: "put signs and units in the contract" },
      { value: "Backend", label: "run the whole chain, not just units" },
      { value: "Frontend", label: "measure on the weakest laptop" },
      { value: "Cloud", label: "next: secure it before exposing it" },
    ],
  },
];
