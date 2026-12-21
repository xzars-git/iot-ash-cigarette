# Robot firmware (ESP32-S3)

The program that runs on the robot's ESP32-S3 N16R8 CAM board. It speaks the MQTT contract in
`contracts/asyncapi.yaml`, so the server and the web app you already have work with it unchanged.

**Status: step 1 of 7 (written, not yet compiled or run on a board).** It joins the Wi-Fi, reaches the broker, says it is
online, and the LED shows how far it got. Nothing can move yet. The next steps (motors, turning, edge sensors, broom,
safety) are in `docs/progress-log.md`.

| File | What it is |
|---|---|
| `platformio.ini` | the board, the memory settings and the MQTT library |
| `src/main.cpp` | the program: Wi-Fi, broker, the `online` message and its last will, the status LED |
| `src/pins.h` | the pin map as code (the reasons are in `docs/pin-map.md`) |
| `src/config.example.h` | copy it to `config.h` and put your Wi-Fi and broker address in it |

## Setup (once)

1. VS Code with the **PlatformIO IDE** extension. Open this folder (`firmware/ashbot`). The blue bar should say
   **Default (ashbot)**. Do not use a project made by the PlatformIO "New Project" wizard: it lacks this board's memory settings.
2. Copy `src/config.example.h` to `src/config.h`. Fill in the Wi-Fi name and password, and the PC's address on the Wi-Fi
   (`ipconfig`, the IPv4 address). `localhost` does not work: the board is another machine. The router must be **2.4 GHz**.
3. Plug the board in with the USB-C port that has the **USB-to-serial chip** (the UART port: the monitor shows the program's
   text only through this one). Windows should list a new COM port (Device Manager, "Ports (COM & LPT)"). If it lists none,
   install the driver for the chip on the board (usually CH340 or CP210x).
4. Click **Build** (the check mark in the blue bar) to test the code, then **Upload** (the arrow), then **Monitor** (the plug).
   If the upload does not start, hold **BOOT**, press **EN/RST** once, release both, and upload again.

## Test 0: blink and Wi-Fi (the board alone, no PC software)

The small LED **IO2** shows the state:

| LED | Meaning |
|---|---|
| fast blink (0.15 s) | no Wi-Fi yet: still joining, or a wrong name or password |
| medium blink (0.5 s) | **Wi-Fi works**, the broker is not reachable yet |
| slow blink (1 s) | online |

When the LED goes to medium blink, the Wi-Fi part is done: the monitor prints the IP and the signal strength. This test does
not need Mosquitto or the server. If the LED never blinks, see "An LED on a breadboard" below.

## Test 1: the robot says "I am online"

1. Make Mosquitto listen on the network. In `mosquitto.conf` add `listener 1883` and `allow_anonymous true` (for this first
   test), restart Mosquitto, and allow port 1883 in the Windows firewall for private networks.
2. Start the server (`python -m ashserver`). The board connects by itself within a few seconds; the LED goes to the slow blink.

The monitor shows:

```text
Ash Sweeper firmware 0.1.0-online, robot id a1b2c3d4e5f6
Wi-Fi: not connected to "your-wifi-name" (yet)
Wi-Fi: connected, ip 192.168.1.37, signal -52 dBm. Broker 192.168.1.10:1883 not reachable yet
Online as a1b2c3d4e5f6
```

In `GET /api/status`, `robots` lists your board with `online: true`. Unplug the board: it goes `online: false` within a few
seconds (the last will). If it does not work, copy the monitor output to me.

## Learn by changing one thing

1. In `blinkMs()` change the slow blink from 1000 to 250. This is all of `millis()` timing.
2. Type a wrong Wi-Fi password in `config.h`. The LED stays fast, and a hint appears after 15 seconds.
3. Stop Mosquitto while the board runs. The LED goes from slow to medium, and comes back when Mosquitto starts again.
4. Carry the board farther from the router, restart it, and read the dBm number in the monitor.
5. In `blink()`, replace the `millis()` logic with `digitalWrite(HIGH); delay(150); digitalWrite(LOW); delay(150);`. The board
   still works, but it reacts up to a fraction of a second late, and a motor could not be stopped in that time. Put it back.

## An LED on a breadboard (Ohm's law)

You need an LED, a 220 Ω resistor (red, red, brown), a breadboard and two jumper wires. Unplug the board first.

```text
GPIO14 ──── 220 Ω ──── LED long leg (+)
                       LED short leg (-) ──── GND
```

Change `PIN_STATUS_LED` in `src/pins.h` to `14` and upload again. The LED only works one way: if it never lights, turn it around.
Why 220 Ω: the pin gives 3.3 V and a red LED keeps about 2 V for itself. The resistor takes the other 1.3 V, so the current is
1.3 V / 220 Ω = about 6 mA: bright, and safe for the pin (the limit is about 20 mA). Without the resistor the current is limited
only by the wires, and it can burn the LED or the pin.
