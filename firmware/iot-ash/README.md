# MQ-135 gas sensor + Wi-Fi + LED (ESP32-S3)

A learning project, kept simple: read a gas sensor, join the Wi-Fi, blink the board's RGB LED **red** while the reading is above 400 (gas or smoke in the air), send the readings to the server on your PC, and when the gas alarm goes off, send a 5 second video of what the camera saw around it.

**Status:** it compiles and links with PlatformIO (checked on the PC that wrote it: `SUCCESS`, 14.5 % of the flash). It has **not
been run on a board yet**.

## Architecture: small modules, one job each

```text
src/main.cpp           the story: "warming up → blue, clean → off, gas → pink blinking"   (about 60 lines)
   │ uses
   ├── lib/GasSensor        reads the MQ-135, smooths it, answers "gas" or "no gas"       ┐ independent parts:
   ├── lib/StatusLed        the RGB LED: a colour, off or blinking                         │ none includes another,
   ├── lib/StatusDisplay    what the LED shows for the state of the whole board                │
   ├── lib/NodeReporter     when to tell the server what: alarms at once, a status every hour  │
   ├── lib/WifiConnection   joins the Wi-Fi and reports what happens                       │ none includes include/
   ├── lib/ServerLink       sends the readings to the server on your PC (MQTT)                  │
   ├── lib/CameraSource     the camera: newest JPEG picture                                     │
   ├── lib/ClipRecorder     keeps the last seconds of pictures, so the lead-up can be saved     │
   └── lib/ClipUpload       sends one clip to the server (HTTP)                                 ┘
   │ is configured by
   └── include/             pins.h (which wire goes where), settings.h (the numbers and colours you tune),
                            config.h (your Wi-Fi name and password: copy config.example.h, git ignores it)
```

The rules that keep it modular:

1. **A module in `lib/` never includes anything from `include/`.** It receives its pin and its numbers through its constructor
   (`GasSensor gas(GAS_PIN, GAS_ON_ABOVE, ...);`). A module may use another module that is handed to it (`ClipRecorder` takes a
   `CameraSource`), but only by reference. So you can copy a `lib/` folder into the robot project and it works unchanged.
2. **`include/` holds what belongs to this one project:** the wiring, the tuning numbers, the secrets.
3. **`main.cpp` only connects the parts.** The hardware calls (`analogRead`, `digitalWrite`, `WiFi.begin`) appear only in `lib/`.
4. **A new part is a new folder:** `lib/Name/src/Name.h` and `Name.cpp`, plus a few lines in `main.cpp`.
5. **Nothing waits.** Every module has an `update()` that returns at once and uses `millis()` for timing, never `delay()`, so the
   sensor, the Wi-Fi and the blinking all run together. Call each `update()` in every `loop()`.

## What each folder of a PlatformIO project is

The standard layout PlatformIO creates. Every `platformio.ini` option is listed at
https://docs.platformio.org/page/projectconf.html (the link is also in the comment of a new `platformio.ini`).

| Folder or file | What it is | What is in it here | In git? |
|---|---|---|---|
| `platformio.ini` | **The settings**: board, platform (`espressif32`), framework (`arduino`), libraries, monitor speed. Each `[env:name]` is one way to build. | the N16R8 board and its memory | yes |
| `src/` | **The program.** `main.cpp` holds `setup()` (runs once) and `loop()` (runs forever). | `main.cpp` | yes |
| `lib/` | **Your own reusable modules**, one subfolder each (`lib/Name/src/Name.h` and `.cpp`). PlatformIO finds and compiles them by itself. | `GasSensor`, `StatusLed`, `WifiConnection`, `ServerLink`, `StatusDisplay`, `NodeReporter`, `CameraSource`, `ClipRecorder`, `ClipUpload` | yes |
| `include/` | **Header files shared by the whole project**, for things specific to it. | `pins.h`, `settings.h`, `config.example.h` | yes, except `config.h` |
| `test/` | Unit tests you run with `pio test`. | empty for now | yes |
| `.pio/` | **Generated:** build output (`firmware.bin`) and downloaded libraries. Safe to delete. | | no |
| `.vscode/`, `.gitignore` | Generated VS Code settings, and what git skips. | | mostly |

The toolchains are stored once in `C:\Users\<you>\.platformio`, shared by all your projects.

```text
Build   platformio.ini ──▶ platform + toolchain (first time only) ──▶ compiles src/ + lib/ ──▶ .pio/build/<env>/firmware.bin
Upload  firmware.bin ──▶ the board, over the USB-to-serial port
Monitor the board's Serial output ──▶ the terminal in VS Code (115200 baud)
```

## Wiring (read this before you power the board)

**"A18" is the wrong pin.** In Arduino code `A18` means **GPIO19**. That pin has two problems:
- it is an **ADC2** pin, and ADC2 stops working while Wi-Fi is on, so the reading would be wrong or zero;
- it is also the **USB D- line** of the board, so a sensor on it can break the upload and the USB connection.

Use **GPIO1** (printed `1` next to the pin; Arduino name `A0`). It is an ADC1 pin, so it keeps working with Wi-Fi.
`include/pins.h` makes the build fail if `GAS_PIN` is not an ADC1 pin (GPIO1 to 10).

**Use a voltage divider.** The MQ-135 module is powered by 5 V, so its AO output can go up to 5 V. The ESP32 pin accepts at most
3.3 V and can be damaged by more. Two 10 k resistors in series make 20 k; with the 10 k above it, the pin gets 2/3 of the voltage:

```text
MQ-135 module                       ESP32-S3 board
VCC ───────────────────────────────  5V
GND ───────────────────────────────  GND
AO ──── 10 kΩ ────┬─────────────────  GPIO1
                  └── 10 kΩ ── 10 kΩ ── GND
```

Leave the module's DO pin unconnected (it is a 5 V on/off output). The program reads AO. Switch the board off when you move wires.

## Run it

1. Copy `include/config.example.h` to `include/config.h`. Put in your Wi-Fi name and password (a 2.4 GHz router).
2. Plug the board in with the **native USB port** (the one wired straight to the chip). In PlatformIO Home, **Devices**, a port such as
   `COM3` appears with `VID:PID=303A:...` (303A is Espressif's number). The monitor text goes over this same port.
3. **Build** (the check mark), **Upload** (the arrow), **Monitor** (the plug). (The first build downloads the MQTT library.)
   **If the upload says "Failed to connect to ESP32-S3: No serial data received"**, the chip is running a program that does not
   listen for the upload. Put it into download mode by hand: hold **BOOT**, press and release **EN/RST** while holding it, then release
   **BOOT**. Click **Refresh** in Devices (the port may change, for example to `COM4`), upload again, and press **EN/RST** once
   when it finishes. After this first upload, the next uploads usually work by themselves.
   If you use the other USB-C port (the one with the USB-to-serial chip), delete the `build_flags` line in `platformio.ini`.
4. At power-up the RGB LED shows a **colour test**: red, green, blue, pink, half a second each. If you see them, the LED pin is right and the
   colours are right. If "red" looks green or blue, the LED uses another colour order. If nothing lights, try `LED_PIN` 38 in `include/pins.h`.
   **The board has several small LEDs: only the one marked `48` is the RGB LED.** The single-colour ones (`ON`, `TX`, `RX`, `IO2`)
   cannot show pink.
5. Then the RGB LED stays **dim blue** for 60 seconds while the sensor warms up. Keep the sensor in clean air. Then it goes **off**.
   If it never lights, your board's RGB LED may be on GPIO38 instead of GPIO48: change `LED_PIN` in `include/pins.h`.
6. The monitor prints one line a second:

```text
Wi-Fi: connecting to "your-wifi-name"...
Warming up the sensor for 60 s. The LED stays blue until it is ready.
Wi-Fi: connected, ip 192.168.1.37, signal -52 dBm
gas  812  warming up
gas  805  clean
gas  452  GAS
```

7. Bring a smoke source or an alcohol swab near the sensor (do not touch it). The number rises above 400, and the LED **blinks red**.
   Move it away: when the number falls below 300 the LED goes off.

## Send the data to the server on your PC

The board sends one reading every 2 seconds to the Ash Sweeper server, over MQTT (the project's message contract). The path:

```text
this board ──Wi-Fi──▶ Mosquitto (MQTT broker, port 1883) ──▶ python -m ashserver ──▶ database ──▶ the web app (Live and Insights)
```

You need three things on the PC. **Mosquitto is not installed on the PC that wrote this project**, so install it first:

1. **Mosquitto** (the MQTT broker): install it from mosquitto.org (Windows installer). Then edit `C:\Program Files\mosquitto\mosquitto.conf`
   (open the editor as Administrator) and add these two lines at the end, for this first test:
   ```text
   listener 1883
   allow_anonymous true
   ```
   Restart it: in PowerShell as Administrator, `Restart-Service mosquitto`. Without a `listener` line, Mosquitto accepts only `localhost`.
2. **The firewall:** allow inbound TCP port 1883 on private networks (Windows Defender Firewall, Advanced settings, Inbound Rules, New Rule, Port).
3. **The server:** in `server`, run `python -m ashserver` (see `server/README.md`). No webcam is needed for this.

`include/config.h` needs the PC's address: `MQTT_HOST` (the IPv4 address from `ipconfig`, on the same Wi-Fi as the board) and `MQTT_PORT` 1883.
The router may give the PC another address later: then change `MQTT_HOST`.

What you see:

```text
Server: connected to 10.44.121.74:1883 as a1b2c3d4e5f6
```

and in the browser (`http://localhost:8000`, after `cd web; npm run build`) the Live page lists your board as online, and its **Air (MQ-135 raw)**
line draws your readings. `GET /api/status` shows the board under `robots` with `telemetry.gas_raw`. After some hours the Insights page
draws "Air by hour of the day" from the same data. Unplug the board: it goes offline within a few seconds (the broker sends its last will).

If the monitor prints "Server: cannot reach ...": Mosquitto is not running, it listens only on `localhost`, `MQTT_HOST` is wrong, or the firewall blocks port 1883.
The board is a sensor node, not a robot: the server lists it among the robots, and a "Clean now" while it is the only one online would send commands nobody listens to.

## What the LED tells you

One RGB LED shows the state of the whole board, so you can read it from across the room.

| What you see | What it means |
|---|---|
| **white → yellow → blue → purple → ...** one solid colour a second | **Everything is fine.** This cycle is the "all safe" signal: white = camera, yellow = gas sensor, blue = Wi-Fi, purple = the server link. |
| **white blinking fast** (and nothing else) | the **camera** is not working (not connected, loose ribbon cable, or no pictures for 5 seconds) |
| **yellow blinking fast** | the **gas sensor** gives no believable reading (a wire off or shorted) |
| **blue blinking fast** | the **Wi-Fi** is not connected |
| **purple blinking fast** | the **server** cannot be reached (Mosquitto off, wrong address, firewall) |
| two or more colours blinking in turn | those parts are all broken, one colour per second |
| **red blinking fast** | **gas alarm**: the reading is above `GAS_ON_ABOVE`. It overrides everything else. The colour tells it from a fault. |

A broken part and the gas alarm blink at the same fast speed (120 ms): the **colour** tells them apart (red = gas). The colours and speeds are in `include/settings.h`.
At power-up the LED shows each colour once (half a second each) as a self-test: if you see them, the LED pin and the colours are right.
The serial monitor prints the same states once a second: `gas  412  clean  camera ok  sensor ok  wifi ok  server ok`.

## What is sent to the server, and when

The server stamps every message with the time it arrives (the board has no clock), so each reading, status and alarm has a time when you open it.

| When | What is sent |
|---|---|
| **the gas alarm starts** | an `alarm` message **at once**: the server makes an alert ("Gas detected by ... (reading 520)") that shows on Records and live on the web page |
| **any part stops working** (camera, gas sensor) | an `alarm` message at once, which the server turns into an **alert** ("the camera is not working", "the gas sensor gives no believable reading"), and a new status |
| the Wi-Fi comes back | an `alarm` message "the Wi-Fi was down for N s" (it could not be told while it was down; outages under 5 s are ignored) |
| the link to the server comes back (the Wi-Fi was fine) | an `alarm` message "the link to the server was down for N s" |
| **the board goes silent** (power, Wi-Fi or the link lost) | the **server itself** raises an alert "... went offline" when the broker announces it (the board's "last will", within about 15 seconds) |
| the link to the server comes up | a first reading and status at once, so the web page is never empty |
| a gas alarm or a broken part | a reading every 2 seconds, so the graph shows the event |
| **everything quiet** | **one reading and one status per hour** (`REPORT_QUIET_MS`) |
| the alarm and a camera that works | the 5 second replay (below) |

An alarm that cannot be sent because the server link is down is kept and sent as soon as it is up. The status (`health`) says: gas sensor ok,
camera ok, Wi-Fi strength, and how long the board has been running. Records shows it under **Sensor nodes**.

## Gas replay: who was there when the alarm went off?

The gas sensor reacts some seconds **after** the smoke starts. So the camera always remembers the last few seconds, and when the
alarm goes off it keeps those seconds plus 2 more, sends the 5 second clip to the server, and you watch it on the **Records** page.

```text
camera ──▶ ClipRecorder (ring of 50 pictures in PSRAM, 10 per second) ──gas alarm──▶ 3 s before + 2 s after
       ──▶ ClipUpload ──HTTP POST──▶ the server (port 8000) ──▶ database ──▶ Records, "Gas replays": play, pause, scrub, jump to the alarm
```

- **The camera:** push the camera's ribbon cable fully into the flat connector on the board (the connector's black latch opens, the cable
  goes in with the contacts the right way, the latch closes). The monitor says `Camera: start failed` if it does not answer.
  The camera pins are in `include/pins.h` (the standard ESP32-S3-CAM wiring); the clip numbers are in `include/settings.h`.
- **Privacy:** the pictures stay in the board's memory and are overwritten every 5 seconds. Only an alarm saves a clip, and only to your server.
- **The server must listen on the network.** By default it listens on `localhost` only. Start it with the address of the PC and a token:
  ```text
  $env:ASH_HTTP_HOST = '0.0.0.0'
  $env:ASH_API_TOKEN = 'choose-a-long-secret'
  python -m ashserver
  ```
  Put the same token in `include/config.h` (`API_TOKEN`), and allow inbound TCP port 8000 in the Windows firewall for private networks.
  Without a token, anyone on the Wi-Fi could use the server's buttons (Clean now, Stop): set one. The web page needs the token once:
  open `http://localhost:8000/?token=choose-a-long-secret`.
- **Test it:** wait for the warm-up, bring smoke or an alcohol swab near the sensor. The monitor prints
  `Gas alarm (reading 520): recording 2 s after the alarm, with 3 s before it.`, then `Clip: saved on the server.` A few seconds later
  the Records page lists **Gas alarm #1**: press **Watch**.
- **Limits:** while the clip is sent (a few seconds), the board does nothing else: the LED and the readings pause. After a clip, the next alarm
  within 60 seconds is ignored (`CLIP_COOLDOWN_MS`). The clip is 640 x 480, 10 pictures per second, about 1 MB. The server keeps the newest 50 clips.
  Not tested on a real board yet: how sharp the picture is in your room, and how long an upload takes on your Wi-Fi.

## Tune it (in `include/settings.h`)

1. `GAS_ON_ABOVE` is 400: above it the LED blinks red. `GAS_OFF_BELOW` is 300: below it the LED goes off. The gap between them
   (hysteresis) stops the LED from flickering when the number sits near 400.
2. Watch the monitor in clean air. If the number often goes above 400 with no gas, raise both numbers (for example 600 and 500).
   The MQ-135 also reacts to your breath, to humidity and to a heater that is still settling, so breathe away from it when you test.
3. `COLOR_GAS` is the pink: `{red, green, blue}`, 0 to 255 each. More green makes it whiter, more blue makes it purple.
   `COLOR_WARMING_UP` is the blue. `BLINK_MS` is the blink speed.
4. `WARM_UP_MS` is 60 s to try it quickly. The datasheet wants minutes to hours of heating before the numbers are stable.

## Limits, and what comes next

- The MQ-135 reacts to smoke, ammonia, alcohol, CO2 and more. It cannot tell cigarette smoke from other gases: it only says "the air changed".
- Readings drift with temperature, humidity and the heater's age. The thresholds are fixed numbers you chose by hand.
- Next steps, each as one more module in `lib/` and a few lines in `main.cpp`: measure the clean-air baseline automatically
  after the warm-up, show the reading on a small web page, send it to the server over MQTT.
