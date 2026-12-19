# Architecture

Status: proposed 2026-12-16; the server, the contract and the ML tools are built since (2026-12-19).
What exists today: [backend-api.md](backend-api.md); server design: [backend-blueprint.md](backend-blueprint.md).
Items marked **(judgement)** are design choices without a direct source.

## Level 1: where the "brain" lives

| Option | How it works | Verdict |
|---|---|---|
| **A. Brain on PC, robot executes** | PC runs webcam, YOLO, ArUco and planning, then sends `{"turn_deg": -27, "dist_cm": 33}` over MQTT. ESP32 drives and keeps itself safe. | **Chosen** (judgement): matches the plan and the webcam must see the whole desk. |
| B. Edge AI on ESP32-S3 | Small quantized model runs on the robot. | Possible, but needs ESP-DL and quantization, and the robot camera cannot see the whole desk. |
| C. ROS 2 + micro-ROS | Industry standard robotics stack. | Too heavy for a first IoT project; needs a host agent. |

Rule: **safety lives in firmware.** If the PC link drops or a TCRT sees an edge, the robot stops by itself,
like ArduPilot's GCS failsafe (no heartbeat for N seconds → take a safe action).

Sources:
- ESP-DL: https://github.com/espressif/esp-dl · https://docs.espressif.com/projects/esp-dl/en/latest/esp32/introduction.html
- micro-ROS on ESP32: https://micro.ros.org/blog/2020/08/27/esp32 · https://developer.espressif.com/blog/2026/11/introducing-micro-ros-component/ · https://components.espressif.com/components/micro-ros/micro_ros_espidf_component/examples
- Failsafe pattern: https://ardupilot.org/rover/docs/rover-failsafes.html · https://ardupilot.org/copter/docs/gcs-failsafe.html

## Level 2: repository layout (monorepo)

```
iot-ash-cigarette/
├── firmware/        # ESP32-S3, PlatformIO
├── server/          # Python: capture → detect → localize → plan → MQTT
├── ml/
│   ├── tools/       # label tool, burst dedupe, training scripts
│   ├── data/        # label .txt + data.yaml only (photos are git-ignored)
│   └── models/      # *.pt git-ignored; README with download link
├── web/             # web app: Dashboard + 3D Simulation (planned, docs/web-app-plan.md)
├── shared/          # ashvision: pixel maths shared by server/ and ml/tools/
├── contracts/       # asyncapi.yaml: the single source of truth for MQTT topics and payloads
├── docs/            # plan, visuals, shopping list, references/
└── README.md
```

MQTT topics (draft, **replaced** by the contract in [backend-blueprint.md](backend-blueprint.md) section 6):

| Topic | Direction | Payload |
|---|---|---|
| `ash/cmd/goto` | PC → robot | `{"turn_deg": -27, "dist_cm": 33}` |
| `ash/state` | robot → PC | `IDLE \| TURNING \| DRIVING \| SWEEPING \| DONE \| ERROR` |
| `ash/telemetry` | robot → PC | battery, temperature, humidity, gas |
| `ash/event/edge` | robot → PC | which TCRT fired |

Topic rules: specific names, no leading `/`, lowercase, never subscribe to bare `#`.

Sources:
- Monorepo: https://monorepo.tools/ · https://nx.dev/docs/kb/what-is-a-monorepo
- AsyncAPI: https://www.asyncapi.com/docs/reference/specification/latest · https://www.asyncapi.com/docs/reference/bindings/mqtt
- Topic design: https://www.hivemq.com/blog/mqtt-essentials-part-5-mqtt-topics-best-practices/ · https://docs.aws.amazon.com/whitepapers/latest/designing-mqtt-topics-aws-iot-core/mqtt-design-best-practices.html
- Large files: https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github · https://docs.github.com/en/enterprise-server@3.20/repositories/creating-and-managing-repositories/repository-limits

## Level 3: inside each component

**Firmware: FreeRTOS tasks + state machine.** The split into 4 tasks is a judgement call built on the FreeRTOS priority model.

| Task | Priority | Job |
|---|---|---|
| `safety_task` | highest | Read TCRT and the link heartbeat, stop the motors at once |
| `motion_task` | high | State machine `IDLE → TURN → DRIVE → SWEEP → DONE`, gyro-checked turns |
| `comms_task` | medium | MQTT in/out |
| `sensor_task` | low | Telemetry every 5 s |

**Server: modular monolith.** One package per job: `vision/` (camera, detect, localize, measure), `mission/`
(a pure state machine + its runner), `mqtt_link.py`, `store/`, `api/`, and `sim/` (a virtual robot until the real
one exists). Each part is testable without the robot. No microservices or Docker.
Full design: [backend-blueprint.md](backend-blueprint.md).

**Web app** (replaces the Flutter idea, 2026-12-19): React + TypeScript, talks only to the server (REST + `/ws`),
never to the broker, so the mission's safety rules apply to every job. Plan: [web-app-plan.md](web-app-plan.md).

Sources:
- FreeRTOS priorities: https://FreeRTOS.org/RTOS-task-priority.html · https://docs.espressif.com/projects/esp-idf/en/v5.0.1/esp32s2/api-guides/freertos-smp.html
- State machines: https://www.embeddedrelated.com/showarticle/723.php · https://embeddedartistry.com/blog/category/state-machines/
- PlatformIO layout: https://docs.platformio.org/en/latest/advanced/unit-testing/structure/index.html
- Monolith first: https://martinfowler.com/bliki/MonolithFirst.html
- Python src layout: https://packaging.python.org/discussions/src-layout-vs-flat-layout/
- Flutter MQTT: https://pub.dev/packages/mqtt_client

## ML pipeline

`raw photos (git-ignored)` → `dedupe bursts` → `label tool` → `labels/*.txt` → `train` → `models/best.pt` → `server/detect.py`

- YOLO format: one `.txt` per image in `labels/`, parallel to `images/`; images with no objects need no label file.
- Split train/val **by session**, not randomly, so near-duplicate photos can't leak across the split.

Sources:
- https://docs.ultralytics.com/datasets/detect
- https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.GroupKFold.html

Links were found by web search on 2026-12-16; full pages were not all read.
