# Ash Sweeper Bot: Portfolio Plan

A palm-sized robot that keeps my desk free of cigarette ash.
A webcam (placed anywhere) spots ash, an AI model on my PC decides when to clean,
and a 2WD robot sweeps the ash into a small dustpan.

**Skills shown:** IoT (ESP32, MQTT), computer vision (YOLO, ArUco pose), robotics basics,
data pipeline, Flutter/web dashboard.

**Hardware:** ordered 2026-12-16, 30 products, Rp 1,061,629 (see `shopping-list.md`).

> **Safety:** sweep **cold ash only**, never a burning cigarette.
> The robot runs on 18650 cells, and lithium cells near embers are a fire risk.

---

## 1. Architecture

**Two triggers, one detection service**

```
[Webcam, auto every 30 s] ──┐
                            ├──> POST /detect {image, source} ──> YOLO ──> ash? ──yes──> MQTT goto (x, y)
[Phone photo, manual] ──────┘                                       └──no──> "desk is clean"
```

- One model + one pipeline for both sources. Run on the server first; later export to TFLite in the Flutter app.
- Real desk is cluttered (cables, cup, tissue, keyboard): the app has a user-drawn **cleaning zone**,
  the robot never leaves it, and the robot camera checks for obstacles ahead.
- Dataset from the real desk, with ash AND with normal mess without ash (tissue, crumbs, shadows),
  so the model learns "tissue ≠ ash". See section 1b.

**Two-stage detection (coarse → fine)**

```
STAGE 1: FIND  (phone app photo / desktop app + fixed webcam)
   phone photo → YOLO → "ash seen" → wake the webcam pipeline (phone = trigger only)
   webcam frame → YOLO → ash box in pixels → project onto the desk plane found from the
   robot's ArUco marker → target relative to the robot, e.g. "30 cm ahead, 10 cm left"
        | MQTT: ashbot/cmd/goto {"turn_deg": -27, "dist_cm": 33}
        v
STAGE 2: CONFIRM  (ESP32-S3 CAM on the robot)
   robot drives stop-and-go: move, stop, webcam re-measures, correct (see section 1a)
   → close-up photo → model: ash here?
        yes → sweep → report "done"
        no  → skip, save image as "false alarm" (training data)
        v
all targets done → IDLE (robot sleeps, waits for the next trigger)
```

```
 [Phone app / Desktop app + webcam] --photo--> [PC: Python + YOLO + homography]
                                                   |  ^
                                         MQTT goto |  | video close-up + status
                                                   v  |
 [ROBOT: ESP32-S3 N16R8 CAM (OV5640) = eye + brain]
   - 2WD kit: 2x TT motors (DRV8833), MG90S servo broom + fixed dustpan
   - 3x TCRT5000 IR edge sensors, MPU6050 (heading, lifted/tipped), INA219 (battery)
   - AHT20+BMP280 (temperature/humidity), MQ-135 (smoke) switched by a MOSFET module
   - Battery Shield V3 + 2x 18650 (5V out)
```

**Room sensors on the robot + scheduler (no desk station)**
- ESP32-S3 uses automatic light sleep with Wi-Fi power save, so it stays on MQTT and wakes on a trigger
  (deep sleep turns Wi-Fi off). Sensor readings run on a timer (e.g. every 10-15 min).
  See [backend-blueprint.md](backend-blueprint.md) section 12.
- On each wake: read AHT20 first (before the boards warm up), switch MQ-135 heater on via the
  MOSFET module, wait ~2-3 min, read, switch it off, publish to MQTT, sleep again.
- Mount AHT20 at the front edge, away from the battery and S3; calibrate an offset against a
  reference thermometer. Show it as "desk temperature (approx.)".
- MQ-135 gives relative values: store a clean-air baseline, detect smoking as a jump above it.
  Use a 10K/20K divider on its analog output (5V → 3.3V ADC). Burn in 24-48 h before first use.
- MOSFET module: FR120N/D4184/LR7843 optocoupler type (variant LR7843 or D4184), Rp 10,200, CNC STORE:
  https://shopee.co.id/MODULE-MOSFET-FR120N-D4184-LR7843-N-CHANNEL-PENGGANTI-RELAY-DRIVER-OPTOCOUPLER-i.62956347.25007368833
  Not the IRF520 module (not fully on at 3.3V).
- Test early: some battery shields switch 5V off when the load is very low (deep sleep), which
  would reset the board. If so, keep a small load or change the wake strategy.

**Key decisions**
- **Phone/webcam finds, robot camera confirms.** Fewer false cleanings, and every
  "false alarm" becomes a labeled image to retrain the model (data flywheel).
- **Localization: the robot is the reference** (section 1a). No markers or paper on the desk,
  no re-calibration when the webcam or monitor height changes.
- **Phone = trigger only.** Its angle changes every photo, so it only says "ash seen";
  the webcam finds where.
- **One board on the robot:** ESP32-S3 CAM has enough free pins for motors + sensors.
- **Power:** Battery Shield V3 with 2x 18650 (parallel, ~2400mAh) gives 5V; no boost converter needed.
- **Safety:** trigger only after 3 "dirty" results in a row, wait ~5 min (cold ash),
  never while a hand or burning cigarette is in the photo; timeout → stop + phone alert.
- **Edge safety = TCRT5000, always on, independent of the PC.** The webcam does not know the
  desk bounds. Black surfaces (mousepad) read as an edge: keep them out of the cleaning area
  or tune the module's potentiometer.
- **AI runs on the PC first.** This reuses my YOLO skills and keeps the ESP32 simple.
  On-device TinyML is a stretch goal.
- **MQTT** connects everything (pub/sub, so each part can be tested alone).

## 1a. Localization: robot as reference

Illustration: `aruco-explainer.html`.

**Idea:** I don't need to know where the webcam is. I only need "where is the ash relative to the robot".

1. One **ArUco marker** (printed, ID 7, 8 × 8 cm, matte paper) lies flat on the robot's roof.
2. The marker size is known, so OpenCV `solvePnP` gives its 3D position and tilt from any camera position.
3. The marker is parallel to the desk, so its plane (shifted down by the marker height) = **the desk plane**.
4. YOLO finds the ash box; its bottom-center pixel is projected onto the desk plane.
5. Result: ash position in the **robot's frame** → `turn_deg` + `dist_cm` → MQTT goto.

**Driving (stop-and-go):** turn in place (MPU6050 gyro checks the angle) → drive a short step →
stop → webcam re-measures (~0.5 s) → correct → repeat. Stop ~8 cm before the ash, then the robot's
ESP32 camera confirms and centers the ash in front of the dustpan → servo sweeps → IDLE.
Target accuracy from the webcam: ±3 cm (the robot camera does the last few cm).

**One-time setup:** lens calibration of the webcam (chessboard photos, ~15 min). It doesn't change
when the webcam moves.

**Limits and fallbacks**
- Robot hidden (monitor, cup, hand) → stop and wait; short gaps use gyro + time (dead reckoning).
  The TT motors have no encoders; add LM393 speed sensors later if needed.
- Far from the camera = less accurate → big marker, webcam ≥ 1080p.
- Marker not found → dashboard warning, robot does not move.
- Tall objects lean in perspective → use the **bottom** of their boxes for no-go zones.

**Map for the dashboard:** a grid of 5 × 5 cm cells: dirty (go), clean, no-go (cup, keyboard, ashtray).

**First test (before the robot arrives):** marker on a small box, move it by hand, check the
error is < 3 cm.

## 1b. Dataset and annotation

**Status (2026-12-16):** two folders in `Dataset Cigarattes Ash/`.
- Phone: 228 files, 187 unique shots, varied angles. Good.
- "Webcam": 252 files, but 148 are burst copies (`_1`, `_2`…) → ~104 unique. Shot by phone, portrait,
  changing angles; the real webcam will be fixed and landscape → re-collect with the real webcam.
- Both from one session (14:21-14:48), same daylight → add night/lamp light, clean desk, fake ash.

**Collection plan**
- Phone: shoot as I really will (low, changing angles). Webcam: fixed angle, so variety comes from
  ash position/amount, light and objects; a script can grab a frame every 1-5 min for days.
- Start with ~150 unique per source, then add photos like the failures (data flywheel).
- Public datasets (smoking, cigarette butts on streets) don't match my desk → skipped for now.

**Annotation (Roboflow, YOLO format)**
- One class: `ash`. One tight box per **cluster** (specks < ~3 cm apart = one box), not per speck.
- Do NOT label: ash inside the ashtray, crumbs, coffee stains, shadows. Clean-desk photos stay
  unlabeled (negatives).
- Split by session/day, not random (burst copies must not leak into the test set):
  70% train, 20% val, 10% locked test.
- Photos are 3072×4096; specks vanish at 640 px → train with `imgsz=1280` or tiling (SAHI).
- Label ~100 by hand, train, then use the model to pre-label the rest.

### MQTT topics (draft, replaced by [backend-blueprint.md](backend-blueprint.md) section 6)

| Topic | Publisher | Payload example |
|---|---|---|
| `ashbot/vision/ash` | PC | `{"detected": true, "confidence": 0.87, "ts": ...}` |
| `ashbot/cmd/clean` | PC / dashboard | `{"source": "manual"}` |
| `ashbot/status` | Robot | `{"state": "cleaning", "battery_v": 3.82, "bin_full": false}` |
| `ashbot/history` | Robot | `{"start": ..., "end": ..., "result": "done"}` |

---

## 2. Phases

Each phase ends with a check I can demo.

| # | Phase | Learn | Done when |
|---|---|---|---|
| 0 | Wokwi basics (while parts ship) | GPIO, Ohm's law, ADC/PWM, `millis()`, MQTT | Blink → button → MQTT message in the simulator |
| 1 | Real ESP32-S3 | Flashing, Serial, breadboard wiring, multimeter | Blink + TCRT5000 read; 18650 cells measured (3.6-4.2 V) |
| 2 | ESP32 → MQTT | Wi-Fi, pub/sub, QoS, JSON payload | Python script on PC receives sensor data |
| 3 | S3 camera stream | Camera config, HTTP stream | Robot camera image visible in Python |
| 4 | Ash detection | Dataset, labeling, YOLO training, evaluation | Model detects ash on a **locked test set** (report precision/recall) |
| 5 | Localization | Lens calibration, ArUco `solvePnP`, desk plane | Marker on a box moved by hand: error < 3 cm |
| 6 | Robot drive | DRV8833, PWM, MPU6050 turns, stop-and-go | Robot reaches a target ±3 cm and **stops at the table edge** (10/10 test) |
| 7 | Broom + confirm | Servo PWM, close-up check | Robot camera confirms ash, servo sweeps it into the dustpan |
| 8 | Full loop | Integration, state machine | Ash detected → robot cleans → status sent, with no human input |
| 9 | Room sensors + scheduler | I2C, deep sleep, MOSFET switching | AHT20/BMP280, MQ-135, INA219 data on MQTT every wake |
| 10 | Dashboard | Web app via the server (REST + /ws), not an MQTT client: [web-app-plan.md](web-app-plan.md) | Desk grid map, history, battery, "Clean now" button work |
| 11 | Portfolio | Docs, video, metrics | README + demo video + architecture diagram published on GitHub |

**Stretch goals:** TinyML on ESP32-S3, docking/charging station, ESP-NOW instead of Wi-Fi.

---

## 3. Shopping list

> **Ordered 2026-12-16** — the final list with reasons and prices is in `shopping-list.md`.
> Everything below in this section is the research history (older designs and carts).

### Buy now (phases 0-4)

| Item | Qty | Est. price |
|---|---|---|
| ESP32-CAM + ESP32-CAM-MB (programmer board) | 1 | Rp 70-90k |
| ESP32 DevKit V1 (USB, 30/38 pin) | 1 | Rp 55-70k |
| Micro-USB **data** cable (not "charging only") | 2 | Rp 30-50k |
| Breadboard 830 holes | 1 | Rp 10-15k |
| Jumper wires (M-M, M-F, F-F, 20 each) | 1 set | Rp 10-15k |
| LED + 220Ω/10kΩ resistor + push button pack | 1 | Rp 10-15k |
| TCRT5000 IR sensor module | 3 | Rp 15-25k |
| **Subtotal** | | **≈ Rp 200-280k** |

The IR sensors are in "now" because phase 1 uses them and they are cheap.

### Buy later (phases 5-6)

| Item | Qty | Est. price |
|---|---|---|
| N20 gear motor 6V (~300 RPM) + wheels | 2 | Rp 60-80k |
| Ball caster (small) | 1 | Rp 5-10k |
| DRV8833 motor driver | 1 | Rp 12-20k |
| Small DC motor + side brush (robot vacuum spare) | 1 | Rp 20-30k |
| Logic-level MOSFET module (AO3400) | 1 | Rp 5-10k |
| LiPo 1S 3.7V ~1000mAh | 1 | Rp 40-55k |
| TP4056 charger **with protection** (USB-C) | 1 | Rp 5k |
| MT3608 boost converter (3.7V → 5V) | 1 | Rp 5-10k |
| Mini slide switch | 1 | Rp 2-5k |
| Chassis: acrylic / PCB board / 3D-print service | 1 | Rp 20-35k |
| Microfiber cloth | 1 | Rp 5-10k |
| **Subtotal** | | **≈ Rp 180-270k** |

**Total ≈ Rp 380-550k.** Pick the cheaper sellers to stay under Rp 500k.
**Optional:** cheap digital multimeter (Rp 50-80k) if money is left.

### ✅ CHOSEN — CNC STORE BANDUNG + battery shop (checked 2026-12-16, variant prices verified)

Robot brain changed to **LOLIN32 Lite**: ESP32 with an on-board LiPo connector and charger
(TP4054 + protection), so it runs on a rechargeable battery and charges over USB.
CNC STORE BANDUNG: 4.9 rating, 939.6K reviews, 8 years on Shopee, ~4 h delivery.

**Shop 1: CNC STORE BANDUNG**

| Item | Qty | Price | Link |
|---|---|---|---|
| ESP32-CAM OV2640 + MB programmer (2K+ sold, 4.9) | 1 | Rp 208,500 | https://shopee.co.id/ESP32-CAM-OV2640-Downloader-Shield-(ESP32-CAM-MB)-%E2%80%93-Modul-Kamera-WiFi-IoT-Siap-Upload!-i.62956347.20236247737 |
| LOLIN32 Lite (WEMOS ESP32 V1.0.0, LiPo charger on board, 118 sold) | 1 | Rp 57,000 | https://shopee.co.id/LOLIN32-WEMOS-ESP32-V1.0.0-WiFi-BLUETOOTH-4MB-DEVELOPMENT-BOARD-ESP-32-i.62956347.20888693961 |
| Breadboard, variant **830P** | 1 | Rp 12,900 | https://shopee.co.id/Breadboard-Solderless-dengan-Berbagai-Ukuran-170P-400p-830P%E2%80%93-Kit-Breadboard-untuk-Proyek-Elektronik-DIY-i.62956347.1063950427 |
| Jumper 20 cm, 40 pcs — variants **Male to Female** + **Male to Male** | 2 | Rp 10,200 each | https://shopee.co.id/Kabel-Jumper-40PCS-20CM-Male-to-Female-Female-to-Female-Male-to-Male-Dupont-%E2%80%93-Kabel-Koneksi-untuk-Breadboard-i.62956347.1063975553 |
| LED 5mm diffused, 30 pcs (red/yellow/green) | 1 | Rp 10,000 | https://shopee.co.id/PAKET-LED-5MM-DIFFUSED-30PCS-MERAH-KUNING-HIJAU-i.62956347.7342724223 |
| Resistor 10 pcs — variants **220 Ohm** + **10K Ohm** | 2 | Rp 2,500 + Rp 1,000 | https://shopee.co.id/10x-Resistor-1-4W-1-Metal-Film-Value-1K-10K-220-330-4K7-10-100-470-Ohm-untuk-Arduino-Elektronika-DIY-i.62956347.7413265159 |
| Tactile push button 6×6 mm | 5 | Rp 500 each | https://shopee.co.id/Tactile-Switch-Push-Button-6x6x5mm-%E2%80%93-2-Pin-Momentary-Push-On-untuk-Elektronik-DIY-i.62956347.7213264709 |
| **Subtotal** | | **≈ Rp 314,800** | |

**Shop 2: bustanrobot (Bandung, 33.1K reviews, 10 years on Shopee)**

| Item | Qty | Price | Link |
|---|---|---|---|
| TCRT5000 single IR module (only 4 in stock) | 3 | Rp 8,500 each | https://shopee.co.id/TCRT5000-TCRT-5000-Obstacle-Avoider-Infrared-Track-Sensor-IR-Module-i.15677110.1724287012 |

**Total now ≈ Rp 340,300** + 2 shipping fees.

**Edge detection for free roaming:** single sensors go at the **front-left and front-right corners**,
pointing down, 2-3 cm **in front of the wheels**, about 3-8 mm above the table (the 3rd is for the rear
or a spare). The 3-way line-follower bar was dropped: its sensors sit close together in the center,
so a corner could pass the edge first when the robot drives at an angle.
Known limit: very dark or glossy tables reflect little IR and can look like an edge. Test on your desk.
(Updated: the webcam does not know the desk edges, so the TCRT5000s are the only edge layer.)

**Buy later (robot phase):** LiPo 3.7V 1000mAh from a16com (Kab. Bandung, 4K+ sold, 4.9), Rp 47,500.
https://shopee.co.id/Baterai-lithium-polimer-1000mah-523450-1500mah-803450-i.6828741.7404713970
Ask the seller first if it has a **JST PH 2.0** connector, and check polarity (red = +) before plugging in.

⚠️ Before buying the battery: ask the seller in chat if it has a **JST PH 2.0** connector
(the LOLIN32 Lite plug). Before plugging in, check **polarity**: red wire must go to **+**
on the board. A reversed battery can destroy the board.

Saving option: ESP32-CAM + MB from MyCNC (Rp 171,000) saves ~Rp 37k, but then it's 3 shops.
The ESP32-CAM stays on a USB power adapter (it doesn't move), so it needs no battery.

### Robot drive parts — CNC STORE BANDUNG (checked 2026-12-16)

Same shop as the rest, so one shipping fee. TT motors instead of N20: the shop has no N20 at a good
price, and the kit is complete (no custom chassis needed). Trade-off: the robot is ~21 × 15 cm.

| Item | Qty | Price | Link |
|---|---|---|---|
| 2WD smart car chassis kit (2-layer acrylic, 2× TT motor 1:48 3.5-9V, 2 wheels, caster, battery case; 693 sold) | 1 | Rp 84,500 | https://shopee.co.id/KIT-SMART-CAR-CHASSIS-CHASIS-2WD-SUMO-ROBOT-OBSTACLE-AVOIDANCE-DIY-i.62956347.7809644769 |
| DRV8833 motor driver (wheels) | 1 | Rp 9,000 | https://shopee.co.id/DRV8833-Motor-Driver-Board-Modul-Driver-Motor-Kecil-Performa-Tinggi-untuk-Arduino-ESP8266-Proyek-Robot-Balance-Car-i.62956347.40218192829 |
| **Servo MG90S, 180°** (broom arm; NOT the "SG90 360 derajat" continuous type) | 1 | Rp 34,000 | https://shopee.co.id/Micro-Servo-Tower-Pro-MG90S-MG90-MG-9M0-G-90S-Half-Metal-Gear-180-derajat-%E2%80%93-Servo-Kecil-untuk-Proyek-Elektronik-i.62956347.7416163149 |
| Small broom head: keyboard-cleaning brush or small paint brush | 1 | ~Rp 5-10k | any store |
| Dustpan: thin plastic sheet (old card / bottle) bent into a pan, thin lip flat on the table | 1 | free | — |
| Microfiber pad under the robot (wipes leftover dust) | 1 | ~Rp 5k | any store |
| **Subtotal** | | **≈ Rp 127,500** + small items | |

Mechanism: fixed dustpan at the front + servo broom that swings and pulls ash into the pan
(1 GPIO, PWM). The pan is also the bin (empty by hand).
Power: Battery Shield V3 5V out → DRV8833 VM, servo V+, ESP32-S3 5V; keep GND common.

### Build tools

| Tool | Why | Price | Link |
|---|---|---|---|
| Soldering iron 936, 60W adjustable (4.9, 1K+ sold) | Header pins on DRV8833/sensors, wires on TT motors | Rp 50,000 (solder only) – Rp 73,000 (+4 tips) | https://shopee.co.id/Solder-Tools-936-60W-Adjustable-Temperature-Control-%E2%80%93-Set-Solder-Listrik-Variabel-Varian-Solder-Only-Solder-4-Mata-Solder-i.62956347.5036838518 |
| Solder wire 0.8 mm 100 g, flux core (Lex Garage, Bandung, 5.0, 296 sold; variants also include a solder stand) | Used with the iron | Rp 11,800 | https://shopee.co.id/Timah-Solder-Wire-0.8mm-100g-Dan-1mm-50g-i.163243548.22304673954 |
| Rosin solder paste 50 g (CNC STORE, 4K+ sold) — NOT the "flux stainless/nikel" (acid, corrodes PCBs) | Clean solder joints | Rp 12,500 | https://shopee.co.id/Pasta-Solder-Minyak-50gr-Untuk-Solder-Rapih-i.62956347.21111188481 |
| Digital multimeter DT-9205A | Check battery voltage, polarity, short circuits | Rp 137,500 | https://shopee.co.id/EXCEL-DT-9205A-DT-9205A-DIGITAL-MULTIMETER-AVO-AVOMETER-MULTITESTER-i.62956347.7409646130 |
| Hot glue gun 20W with on/off (Bandung, 4.9, 63 sold) + glue sticks | Mount servo, camera, dustpan, broom | Rp 23,000 | https://shopee.co.id/Lem-Tembak-ON-OFF-Hot-Melt-Glue-Gun-On-Off-20WATT-40-WATT-i.1576680964.50759047032 |
| Magnetic precision screwdriver set (Lex Garage, 5.0, 522 sold) | Chassis kit + module screws | Rp 34,104 | https://shopee.co.id/Obeng-Set-Magnet-Reparasi-HP-Laptop-Model-Mijia-Wiha-i.163243548.19246408216 |
| Double tape, strong, transparent (Lex Garage, 1K+ sold) | Fix the battery shield, sensors | Rp 14,800 | https://shopee.co.id/Double-Tape-Super-Kuat-Doble-Dobel-Tip-Bening-Transparan-i.163243548.23523091855 |
| Cutter DELI (Lex Garage, 5.0, 264 sold) | Cut plastic for the dustpan, tape | Rp 31,164 | https://shopee.co.id/Cutter-Besar-Kecil-Utility-Knife-DELI-Home-Premium-Kater-Cuter-i.163243548.19686389549 |
| Small cable ties | Tidy wires | ~Rp 5-10k | any minimarket / hardware store |

### (old) Two-shop cart (Bandung): MyCNC + ALFA ELECTRONICS (checked 2026-12-16)

⚠️ Price error: the ALFA DevKitC "ESP32" variant is **Rp 105,753**, not Rp 37,420.

Uses the cheaper **ESP32-CAM OV2640 + MB** (as in the original plan).
MyCNC: Bandung, 16.1K reviews, 99% chat reply, ~4 h delivery.

**Shop 1: MyCNC (4 listings)**

| Item | Qty | Price | Link |
|---|---|---|---|
| ESP32-CAM OV2640 + MB programmer (106 sold, 4.8) | 1 | Rp 171,000 | https://shopee.co.id/ESP32-CAM-OV2640-WITH-DOWNLOADER-SHIELD-ESP32-CAM-MB-PROGRAMER-i.1057216196.23982967361 |
| Breadboard MB-102, 830 points | 1 | Rp 27,750 | https://shopee.co.id/BREADBOARD-MB-102-SOLDERLESS-830-830P-A-i.1057216196.27823474442 |
| Jumper 20 cm M-F, 40 pcs | 1 | Rp 33,750 | https://shopee.co.id/40PCS-JUMPER-CABLE-KABEL-20CM-MALE-TO-FEMALE-DUPONT-FOR-BREADBOARD-A-i.1057216196.28125899854 |
| Jumper 20 cm M-M, 40 pcs | 1 | Rp 33,750 | https://shopee.co.id/40PCS-JUMPER-CABLE-KABEL-20CM-MALE-TO-MALE-DUPONT-FOR-BREADBOARD-A-i.1057216196.27375899870 |
| **Subtotal** | | **Rp 266,250** | |

**Shop 2: ALFA ELECTRONICS (5 listings)**

| Item | Qty | Price | Link |
|---|---|---|---|
| ESP32 DevKitC WROOM-32D (variant "ESP32 DEVKIT") | 1 | Rp 37,420 | https://shopee.co.id/ESP32-DevKitC-ESP32-WROOM-32D-i.18800073.40808825466 |
| TCRT5000 IR module | 3 | Rp 47,832 | https://shopee.co.id/TCRT5000-LINE-TRACKING-SENSOR-REFLECTIVE-IR-MODULE-FOR-ARDUINO-ROBOT-i.18800073.28272860811 |
| LED 5mm | 10 | Rp 5,250 | https://shopee.co.id/Led-5mm-3mm-Warna-Merah-Kuning-Hijau-Red-Yellow-Green-i.18800073.42514077848 |
| Resistor 1/4 W (220Ω ×10, 10kΩ ×10) | 20 | Rp 5,260 | https://shopee.co.id/Resistor-1-4-Watt-i.18800073.57056249344 |
| Tactile push button 12×12 mm | 4 | Rp 8,400 | https://shopee.co.id/Tactile-Tact-Push-Button-Switch-12-x-12mm-Switch-Push-Button-AE--i.18800073.44428752558 |
| **Subtotal** | | **Rp 104,162** | |

**Total ≈ Rp 370,000** + 2 shipping fees.
Cheaper variant: buy the two jumper sets at ALFA instead (Rp 30,978 total), saving ~Rp 36k,
but then MyCNC has only 2 listings.

### One-shop cart: ALFA ELECTRONICS, Bandung (checked 2026-12-16)

Shop: ALFA ELECTRONICS (Shopee, KOTA BANDUNG, ~40 min instant delivery, 7.9K reviews, joined 10 years ago).
ALFA has **no plain ESP32-CAM (OV2640) board**, only the MB programmer, so the camera here is the
**ESP32-S3 N16R8 + OV5640** (more pins, PSRAM, native USB, better for on-device AI later).

| Item | Qty | Unit price | Subtotal | Link |
|---|---|---|---|---|
| ESP32-S3 WROOM N16R8 CAM OV5640 (USB-C) — **stock: 1** | 1 | Rp 216,713 | Rp 216,713 | https://shopee.co.id/ESP32-S3-WROOM-N16R8-CAM-OV5640-Development-Board-WiFi-Bluetooth-5MP-USB-Type-C-i.18800073.50113202898 |
| ESP32 DevKitC WROOM-32D (pick variant "ESP32 DEVKIT", not "+EXPANSION") | 1 | Rp 37,420 | Rp 37,420 | https://shopee.co.id/ESP32-DevKitC-ESP32-WROOM-32D-i.18800073.40808825466 |
| Breadboard GL-12, 840 points | 1 | Rp 21,430 | Rp 21,430 | https://shopee.co.id/Breadboard-GL-12-840-point-i.18800073.40453302120 |
| Jumper 20 cm, 40 pin (buy variant M-M and M-F) | 2 | Rp 15,489 | Rp 30,978 | https://shopee.co.id/Kabel-Jumper-20CM-40Pin-Male-to-Male-Male-to-Female-i.18800073.42060735328 |
| TCRT5000 IR module | 3 | Rp 15,944 | Rp 47,832 | https://shopee.co.id/TCRT5000-LINE-TRACKING-SENSOR-REFLECTIVE-IR-MODULE-FOR-ARDUINO-ROBOT-i.18800073.28272860811 |
| LED 5mm (mixed colors) | 10 | Rp 525 | Rp 5,250 | https://shopee.co.id/Led-5mm-3mm-Warna-Merah-Kuning-Hijau-Red-Yellow-Green-i.18800073.42514077848 |
| Resistor 1/4 W (220Ω ×10, 10kΩ ×10) | 20 | Rp 263 | Rp 5,260 | https://shopee.co.id/Resistor-1-4-Watt-i.18800073.57056249344 |
| Tactile push button 12×12 mm | 4 | Rp 2,100 | Rp 8,400 | https://shopee.co.id/Tactile-Tact-Push-Button-Switch-12-x-12mm-Switch-Push-Button-AE--i.18800073.44428752558 |
| **Total (before shipping)** | | | **≈ Rp 373,000** | |

Not in ALFA: a plain USB **data** cable. The S3 uses USB-C; check the DevKitC port type and reuse
a phone cable that can transfer files.

Budget note: this leaves about Rp 127k of the Rp 500k for the robot parts (estimated Rp 180-270k),
so the robot phase will need extra budget, or buy only 1 TCRT5000 now (saves ~Rp 32k).

### Other Shopee links (checked 2026-12-16)

Real price found: the ESP32-CAM + MB set is about **Rp 171k**, higher than my first estimate.

- ESP32-CAM OV2640 + MB, Rp 171k, rating 4.8, Bandung:
  https://shopee.co.id/ESP32-CAM-OV2640-WITH-DOWNLOADER-SHIELD-ESP32-CAM-MB-PROGRAMER-i.1057216196.23982967361
- Same set, Rp 171k, rating 4.9, Bandung (another shop):
  https://shopee.co.id/ESP32-CAM-OV2640-WITH-DOWNLOADER-SHIELD-ESP32-CAM-MB-PROGRAMER-i.295531336.29503209258
- MB board only (if you buy the camera board elsewhere), Rp 29k, rating 5.0:
  https://shopee.co.id/ESP32-CAM-MB-MICRO-USB-Download-Module-for-ESP32-CAM-Development-Board-i.292092948.22001642930

Search links (sorted by best-selling) for the other "buy now" items:
- ESP32 DevKit V1: https://shopee.co.id/search?keyword=esp32%20devkit%20v1%2030%20pin&sortBy=sales
- Micro-USB data cable: https://shopee.co.id/search?keyword=kabel%20micro%20usb%20data&sortBy=sales
- Breadboard 830: https://shopee.co.id/search?keyword=breadboard%20830&sortBy=sales
- Jumper wires: https://shopee.co.id/search?keyword=kabel%20jumper%20male%20female%2040&sortBy=sales
- LED + resistor + button kit: https://shopee.co.id/search?keyword=paket%20led%20resistor%20push%20button%20arduino&sortBy=sales
- TCRT5000: https://shopee.co.id/search?keyword=tcrt5000%20modul&sortBy=sales

### Buying tips
- Check reviews and recent sales; avoid sellers with "no test" listings.
- ESP32-CAM: make sure the camera (OV2640) and **MB board** are included.
- LiPo: check that the connector fits the TP4056 / your wiring (JST-PH 2.0 is common).

---

## 4. Portfolio deliverables
- GitHub repo: firmware (robot + camera), Python vision service, dashboard
- README with architecture diagram, MQTT topics, wiring diagram
- Model card: dataset size, test set, precision/recall
- Demo video (60-90 s): ash appears → detection → robot cleans → dashboard updates
- Short write-up: problems faced and how I verified each part
