# Robot firmware (ESP32-S3)

The program that runs on the robot's ESP32-S3 N16R8 CAM board. It speaks the MQTT contract in
`contracts/asyncapi.yaml`, so the server and the web app you already have work with it unchanged.

**Status: step 1 of 7 (written, not yet compiled or run on a board).** It connects to Wi-Fi and the broker and says it is
online. Nothing can move yet. The next steps (motors, turning, edge sensors, broom, safety) are in `docs/progress-log.md`.

| File | What it is |
|---|---|
| `platformio.ini` | the board, the memory settings and the MQTT library |
| `src/main.cpp` | the first program: Wi-Fi, broker, the `online` message and its last will |
| `src/pins.h` | the pin map as code (the reasons are in `docs/pin-map.md`) |
| `src/config.example.h` | copy it to `config.h` and put your Wi-Fi and broker address in it |

## Test 1: the robot says "I am online"

You need: the board with its USB cable, your PC, the Wi-Fi your PC is on. **No battery, no motors, no sensors.**

1. Install **VS Code** and its **PlatformIO IDE** extension (it downloads the toolchain by itself the first time).
2. Open the folder `firmware/ashbot` in VS Code.
3. Copy `src/config.example.h` to `src/config.h`. Fill in the Wi-Fi name and password, and the PC's address on the Wi-Fi
   (`ipconfig`, the IPv4 address). `localhost` does not work: the board is another machine.
4. Start Mosquitto on the PC and make it listen on the network, not only on `localhost` (listener 1883, `allow_anonymous true`
   in `mosquitto.conf`, for the first test). Allow port 1883 in the Windows firewall for private networks.
5. Plug the board into the PC with the USB-C port that has the **USB-to-serial chip** (the UART port: the monitor shows the
   program's text only through this one). Windows should list a new COM port (Device Manager, "Ports (COM & LPT)"). If it
   lists none, install the driver for the chip on the board (usually CH340 or CP210x). If the upload does not start, hold the
   **BOOT** button, press **EN/RST** once, release both, and upload again.
6. Click **Upload** (the arrow in the blue bar), then **Monitor** (the plug icon).

You should see:

```text
Wi-Fi.... connected, ip 192.168.1.37
MQTT. connected as a1b2c3d4e5f6
```

Then start the server (`python -m ashserver`) and open the Live page. In `GET /api/status`, `robots` lists your board with
`online: true`. Unplug the board: it goes `online: false` within a few seconds (the last will).

If it does not work, copy the monitor output to me. The usual causes: the wrong Wi-Fi password, the PC's firewall, Mosquitto
listening on `localhost` only, or the wrong USB-C port.
