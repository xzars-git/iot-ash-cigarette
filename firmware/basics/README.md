# Basics: blink an LED and connect to Wi-Fi

A small first project to learn the fundamentals before the robot code in `../ashbot`. You need the board with its USB
cable and nothing else for Part A.

| File | What it is |
|---|---|
| `platformio.ini` | the board settings (the same as the robot's) |
| `src/main.cpp` | the program: the LED blinks fast while connecting and slow once connected |
| `src/config.example.h` | copy it to `config.h` and put your Wi-Fi in it |

**Status: written, not yet compiled or run on a board** (PlatformIO is not installed on the PC that wrote it).

## Part A: the on-board LED and Wi-Fi (no wiring)

1. In VS Code, open the folder `firmware/basics` (File, Open Folder). Wait for PlatformIO to finish its setup.
2. Copy `src/config.example.h` to `src/config.h`. Fill in your Wi-Fi name and password. The router must have **2.4 GHz**:
   the ESP32-S3 cannot join a 5 GHz-only network.
3. Plug the board in with the USB-C port that has the USB-to-serial chip (the UART port). Check that Windows shows a new
   COM port (Device Manager, "Ports (COM & LPT)").
4. Click **Upload** (the arrow in the blue bar), then **Monitor** (the plug icon).

What you should see:

- the small LED **IO2** blinks fast for a moment, then **slowly** (once a second) when the Wi-Fi is connected;
- the monitor prints:

```text
Connecting to "your-wifi-name"...
Connected to "your-wifi-name": ip 192.168.1.37, signal -52 dBm
```

If the LED blinks fast for good, the monitor tells you after 15 seconds what to check. If the IO2 LED does not blink at all,
your board's LED may sit on another pin: try the RGB LED (GPIO48 needs a different library) or use Part B.

## Part B: an LED on a breadboard (to see Ohm's law work)

You need: one LED, one 220 Ω resistor (red, red, brown), a breadboard, two jumper wires. Unplug the board first.

```text
GPIO14 ──── 220 Ω ──── LED long leg (+)
                       LED short leg (-) ──── GND
```

1. In `src/main.cpp` change `constexpr int LED_PIN = 2;` to `14`, then upload again.
2. The LED now blinks the same way. If it never lights, turn the LED around: it only works one way.

Why 220 Ω: the pin gives 3.3 V and a red LED keeps about 2 V for itself. The resistor takes the other 1.3 V, and
Ohm's law says the current is 1.3 V / 220 Ω = about 6 mA: bright and safe for the pin (the limit is about 20 mA).
Without the resistor the current is limited only by the wires, and it can burn the LED or the pin.

## Small experiments (change one thing, upload, watch)

1. Change `BLINK_CONNECTED_MS` to 250. The slow blink gets faster. This is the whole of `millis()` timing.
2. Type a wrong password in `config.h`. The LED stays fast, and the hint appears after 15 seconds.
3. Carry the board farther from the router. Watch the dBm number in the monitor drop (restart the board to read it again).
4. In `blink()`, replace the `millis()` logic with `digitalWrite(HIGH); delay(150); digitalWrite(LOW); delay(150);` and make the
   connected blink 1000 ms. The board still works here, but the Wi-Fi report can arrive up to a second late. Put the original back:
   the robot will have motors to stop, and `delay()` would freeze them too.

## Next

When this works, go to `../ashbot` (Test 1): the same Wi-Fi code, plus the broker and the "I am online" message.
