/**
 * The interview deck's content: the project told in build order, one decision per slide. Each slide says what was
 * chosen, what it was chosen over, and why, plus the measured result where there is one, so a technical question
 * ("why MQTT?", "how accurate is it?") has its answer on screen. Content only: pages/Deck.tsx draws it,
 * deck/DeckModel.tsx draws the 3D shots.
 *
 * The deck has two parts: the build story in order (this file), then what each engineering field taught me, with
 * the attempts that failed first (deck/fields.ts). Every slide has a figure: a picture, a chart, a diagram, numbers
 * or the attempts.
 *
 * Every number here comes from docs/progress-log.md, docs/architecture.md or the model READMEs: update them together.
 */
import { FIELDS } from "./fields";
import type { Slide } from "./types";

const BUILD: Slide[] = [
  {
    id: "title", title: "Ash Sweeper Bot",
    lead: "A small robot that finds cigarette ash on my desk through a webcam and sweeps it into its dustpan. " +
      "I built every layer: the hardware plan, the ash model, the localization, the server, and this web app.",
    facts: [{ value: "4", label: "layers: robot, vision, server, web" }, { value: "1", label: "person" }],
    shot: { position: [2.9, 1.8, 3.1], target: [0.3, 0.5, 0] },
  },
  {
    id: "problem", title: "The problem, and what done means",
    lead: "Ash lands around the ashtray every day. Done means: ash is seen, the robot drives there, sweeps it, " +
      "and reports back, with no human input and without ever driving off the desk.",
    choices: [
      { pick: "Every phase ends with a check I can demo", why: "A learning project drifts without a finish line: " +
        "each phase has a test, like \"reaches a target within 3 cm, stops at the edge 10 of 10 times\"." },
      { pick: "Software first, robot later", why: "The parts ship slowly. The vision, server and web app can be " +
        "proven now against a simulated robot that speaks the real protocol." },
    ],
    picture: { src: "deck/desk.jpg", alt: "My desk from the webcam above it: ash spread around the ashtray, outlined in orange",
      caption: "The real desk, from the webcam above the monitor. The orange outlines are the ash the robot has to clear." },
  },
  {
    id: "why-ai", title: "Why AI, and not just sensors like a robot vacuum?",
    lead: "Honestly, sensors alone would do: a vacuum-style robot with cliff and bump sensors, sweeping the whole " +
      "desk on a timer. I chose vision on purpose, because I wanted one project that covers every field.",
    choices: [
      { pick: "Not the best practice, on purpose", why: "For this job alone, a sensor-only robot is cheaper and " +
        "simpler. I know that, and I took the harder path to learn AI on a robot end to end." },
      { pick: "One project, five fields", why: "AI to find the ash, IoT for the robot, a backend to decide, a " +
        "frontend to watch it, and the cloud next: each field has a real job here, not a demo." },
      { pick: "What vision does buy", why: "The robot drives only to the ash it sees, around the things on my " +
        "desk, and every job keeps a before photo." },
    ],
    table: {
      head: ["", "Sensors only (vacuum style)", "This design (webcam + AI)"],
      rows: [
        ["Finds ash", "does not: cleans everything", "YOLO outlines each patch"],
        ["Plans a path", "random or bump-and-turn", "drives to the patch, in cm"],
        ["Parts", "robot only", "robot + webcam + PC"],
        ["Cost and effort", "low", "higher"],
        ["What I learn", "embedded", "AI, IoT, backend, frontend, cloud"],
      ],
    },
  },
  {
    id: "architecture", title: "Brain on the PC, the robot only executes",
    lead: "The PC sees, decides and plans. The robot gets short commands like \"turn -27°, drive 15 cm\" and keeps " +
      "itself safe.",
    flow: ["Webcam", "YOLO: ash", "ArUco: where", "Mission", "MQTT", "Robot"],
    choices: [
      { pick: "PC does the AI", over: "AI on the ESP32-S3", why: "Only a webcam above the desk sees the whole desk; " +
        "the robot's camera sees a few cm. It also reuses my YOLO skills and keeps the firmware simple." },
      { pick: "Plain MQTT + a small server", over: "ROS 2 + micro-ROS", why: "ROS 2 is the industry stack, but too " +
        "heavy for a first IoT project: it needs a host agent and a lot of setup for one robot." },
      { pick: "Safety lives in the firmware", why: "If the link drops or an edge sensor fires, the robot stops by " +
        "itself, like ArduPilot's failsafe. The PC is a convenience, never the safety." },
    ],
    table: {
      head: ["Layer", "Runs on", "Built with", "Talks to"],
      rows: [
        ["AI / vision", "PC", "YOLO11n-seg, OpenCV, ArUco", "mission (in process)"],
        ["Backend", "PC", "Python, FastAPI, SQLite", "broker, web app"],
        ["Messaging", "PC", "Mosquitto (MQTT)", "server, robot"],
        ["IoT", "robot", "ESP32-S3, FreeRTOS", "broker over Wi-Fi"],
        ["Frontend", "any browser", "React, three.js", "server (REST + WebSocket)"],
        ["Cloud (next)", "AWS", "server + broker", "everything above"],
      ],
    },
  },
  {
    id: "system-design", title: "System design: what happens when a part fails",
    lead: "One robot on one desk, but designed like a real system: one owner for every decision, and a safe " +
      "answer for every failure.",
    choices: [
      { pick: "One owner for commands", why: "Only the mission sends commands. The web app asks the server, " +
        "never the robot, so two people cannot drive it at once." },
      { pick: "Fail safe, not fail silent", why: "Every failure stops the robot and leaves a line in the story " +
        "log and the database, so I can see why afterwards." },
    ],
    table: {
      head: ["If this happens", "The system does"],
      rows: [
        ["Wi-Fi or broker drops", "the robot stops by itself; its last will tells the server (the simulated robot does this today)"],
        ["No ack in 10 s", "the server sends stop and aborts the job"],
        ["Marker lost or scene moving", "the mission pauses and measures again"],
        ["2 failed steps in a row", "the job aborts instead of looping"],
        ["Edge sensor fires", "the robot stops at once, without asking the PC (firmware, planned)"],
        ["A second robot", "its own topics, ashbot/<id>/…, same server"],
      ],
    },
  },
  {
    id: "hardware", title: "Hardware: one board, cheap parts, each with one job",
    lead: "An ESP32-S3 with a camera drives a round 2WD kit. Every part was picked for one job and checked against " +
      "its datasheet.",
    choices: [
      { pick: "ESP32-S3 CAM", why: "Wi-Fi, a camera for the close-up check, and enough free pins for motors and " +
        "sensors: one board instead of two." },
      { pick: "DRV8833 driver", why: "A GPIO pin cannot power a motor; this small driver runs both TT motors at 3.3 V logic." },
      { pick: "MPU6050 + 3 TCRT5000", why: "The gyro makes turns exact (the motors have no encoders). The IR " +
        "sensors see the table edge with no help from the PC." },
    ],
    shot: { position: [0.2, 3.1, 3.0], target: [0.2, 0.5, 0], xray: true },
  },
  {
    id: "dataset", title: "The data: my own desk, outlined by hand",
    lead: "Phone photos first, then photos from the real webcam, each ash patch outlined in my own annotator. " +
      "Clean desks are in too: they teach the model what is not ash.",
    choices: [
      { pick: "Outlines (segmentation)", over: "boxes", why: "Ash is a loose, odd-shaped spread. An outline gives " +
        "its real area and centre, which is where the robot has to drive." },
      { pick: "A test set locked away", why: "61 photos from separate sessions are never trained on or tuned on, " +
        "so the scores below are honest." },
    ],
    picture: { src: "deck/dataset.jpg", alt: "Twelve desk photos: ten with orange outlines around the ash, two clean desks",
      caption: "Training photos with my outlines. Top: phone. Middle and bottom: webcam. Last two: clean desks." },
    facts: [{ value: "353 / 123", label: "photos to train / to check (val)" }, { value: "61", label: "test photos, locked" }],
  },
  {
    id: "model", title: "Finding ash: a small YOLO model, trained on my desk",
    lead: "YOLO11n segmentation, labeled with my own annotator. The hard part was not training: it was the gap " +
      "between phone photos and the real webcam.",
    choices: [
      { pick: "Split data by session", over: "a random split", why: "Burst photos are near copies; a random split " +
        "leaks them into the test set and the score lies. The test set is locked." },
      { pick: "More live data", over: "a lower confidence threshold", why: "I tuned the threshold on val: the curve " +
        "was flat. Missed ash gets no prediction at all, so recall must come from data." },
    ],
    facts: [
      { value: "26 → 54", label: "live webcam patches found, run 2 → run 5 (of 91)" },
      { value: "0.97", label: "live precision, run 5" },
      { value: "0 / 32", label: "false alarms on clean desks" },
    ],
    picture: { src: "deck/predictions.jpg", alt: "Sixteen webcam photos, each with the ash filled in blue and a score of 0.8 to 0.9",
      caption: "Run 5 on val photos it never trained on: the filled shape is the model's answer, the number its confidence." },
    chart: true,
  },
  {
    id: "localization", title: "Where is the ash? Measured from a sheet of paper",
    lead: "A printed ArUco marker of known size gives its exact pose from any camera angle. Its plane is the desk, " +
      "so every ash pixel becomes a point in centimetres.",
    choices: [
      { pick: "ArUco + solvePnP", over: "a fixed, measured camera", why: "No re-calibration when the webcam or " +
        "monitor moves; only the lens is calibrated once, with a chessboard." },
      { pick: "Check against one plane", over: "tape-measure spots", why: "The marker always lies on the same desk, " +
        "so the spread of all its poses off one plane is the pose error." },
    ],
    facts: [
      { value: "138 / 151", label: "photos where the marker was found" },
      { value: "15 mm", label: "95% of points 50 cm away (goal: 30 mm)" },
      { value: "0.56°", label: "median tilt error" },
    ],
    picture: { src: "deck/chessboard.jpg", alt: "About five thousand blue dots spread over the whole camera frame, on a 3 by 3 grid",
      caption: "Lens calibration: all 54 corners from each of 93 chessboard photos. Every zone of the picture is covered, " +
        "so the edges are corrected too. Error: 0.46 px." },
  },
  {
    id: "driving", title: "Driving: stop, measure, go",
    lead: "The robot never drives blind for long: it turns, drives at most 15 cm, stops, and the webcam measures again.",
    choices: [
      { pick: "15 cm steps with re-measuring", over: "one long drive", why: "TT motors have no encoders and slip; " +
        "the webcam corrects the drift every step." },
      { pick: "Stop with the ash 12 cm ahead", why: "Distances are from the turning centre. I first stopped at 5 cm " +
        "and the robot \"swept\" under itself; the number now comes from the dustpan's real position." },
    ],
    flow: ["Measure", "Turn", "Drive ≤ 15 cm", "Stop"],
    loop: "measure again, until the ash is 12 cm ahead: then sweep",
  },
  {
    id: "sweeper", title: "The sweeper: one servo, like an excavator",
    lead: "An arm comes down in front, drags the ash back over the dustpan lip, and lifts away. Its brush hangs on a " +
      "hinge, so the way back never pushes ash out.",
    choices: [
      { pick: "Front arm + one-way flap", over: "a broom swinging in from the side", why: "A side swing needs room " +
        "beside the robot and pushes ash back on the return. The flap needs no second motor." },
      { pick: "Sized to the real kit", why: "The model is built by script from the shopping list, so the AR robot " +
        "on the webcam is as big as the real one." },
    ],
    shot: { position: [0.9, 0.75, 2.6], target: [0.75, 0.45, 0], sweep: true },
  },
  {
    id: "messaging", title: "Messages: MQTT with a written contract",
    lead: "Server and robot talk over MQTT topics. Every topic and payload is defined once, in an AsyncAPI file.",
    choices: [
      { pick: "MQTT pub/sub", over: "HTTP calls to the robot", why: "Each part can be tested alone, the robot can " +
        "sleep and wake, and the last will tells the server when it drops off." },
      { pick: "One contract file", why: "contracts/asyncapi.yaml is the source of truth; the server, the simulator " +
        "and later the firmware follow it." },
      { pick: "The web app never touches MQTT", why: "It talks only to the server, so every job goes through the " +
        "mission's safety rules." },
    ],
    flow: ["Server", "Broker", "Robot"],
    loop: "the robot answers on its own topics: ack, state, telemetry, and its last will if it drops",
  },
  {
    id: "server", title: "The server: a modular monolith with a pure core",
    lead: "One Python process: vision, mission, MQTT link, store and API, each its own package. The mission is a pure " +
      "function, so every safety rule is a unit test.",
    choices: [
      { pick: "Modular monolith", over: "microservices + Docker", why: "One person, one PC: monolith first, split " +
        "only when a part needs it." },
      { pick: "Pure state machine", why: "step(state, event) returns the new state and the effects. No robot, " +
        "broker or camera needed to test it." },
      { pick: "FastAPI + SQLite", why: "REST and a live WebSocket in one small stack; jobs, events and the before " +
        "photo fit in one file database." },
    ],
    flow: ["Idle", "Locating", "Driving", "Sweeping"],
    loop: "back to Locating until the desk is clean; Paused if the marker is lost or the scene moves",
    facts: [{ value: "88", label: "server tests, incl. a full simulated job" }],
  },
  {
    id: "simulation", title: "A virtual robot on the real desk",
    lead: "Until the robot exists, a simulated one joins the broker as its own client, speaks the real contract and " +
      "cleans the real ash the webcam sees.",
    choices: [
      { pick: "Simulate the robot, not the server", why: "The mission has no simulation code at all: it gets the " +
        "same measurements and messages as with the real robot." },
      { pick: "AR on the live webcam", why: "The 3D robot is drawn in the webcam's own perspective, so it drives " +
        "to the real ash on the real desk." },
    ],
    shot: { position: [0.01, 4.4, 1.2], target: [0.2, 0, 0], sweep: true },
  },
  {
    id: "web", title: "The web app: light enough for an old laptop",
    lead: "Live AR view, a 3D map of how the system works, the job records, and this deck. Built to run on an i3 " +
      "laptop with 4 GB of RAM.",
    choices: [
      { pick: "React + Three.js in the browser", over: "a Flutter app", why: "One codebase for any screen on the " +
        "LAN; the 3D world and the AR view need WebGL anyway." },
      { pick: "Merge the 3D model by material", why: "Draw calls are what a laptop GPU pays for: one mesh per " +
        "material instead of one per part." },
    ],
    bars: [{ value: 206, label: "draw calls: one mesh per part" }, { value: 31, label: "draw calls: merged by material" }],
    facts: [{ value: "< 1 MB", label: "robot model" }],
  },
];

export const SLIDES: Slide[] = [...BUILD, ...FIELDS];
