# MQ-135 gas sensor + Wi-Fi + LED (ESP32-S3)

A learning project: read a gas sensor, join the Wi-Fi, and blink the LED while there is gas or smoke in the air. The board
also serves a small web page with the live reading.

**Status: written, not yet compiled or run on a board** (PlatformIO is not installed on the PC that wrote it). If **Build**
shows a red error, copy it to me.

| File | What it is |
|---|---|
| `platformio.ini` | the board and its memory settings (N16R8) |
| `src/main.cpp` | the program (the comment at the top says what it teaches) |
| `src/config.example.h` | copy it to `config.h` and put your Wi-Fi in it |

## What the folders of a PlatformIO project are

This is the standard layout PlatformIO creates. The full list of `platformio.ini` options is at
https://docs.platformio.org/page/projectconf.html (the link is also in the comment of a new `platformio.ini`).

| Folder or file | What it is | In git? |
|---|---|---|
| `platformio.ini` | **The project's settings**: the board, the platform (`espressif32`), the framework (`arduino`), build flags, libraries (`lib_deps`), the monitor speed. Each `[env:name]` is one way to build; the blue bar's "Default (...)" picks one. | yes |
| `src/` | **Your code.** Every `.cpp` here is compiled. `main.cpp` holds `setup()` (runs once) and `loop()` (runs forever). Our `config.h` (the Wi-Fi password) lives here too. | yes, except `config.h` |
| `include/` | Header files (`.h`) shared by the whole project. Empty for now: our small headers sit next to `main.cpp`. | yes |
| `lib/` | Your own libraries, one subfolder each (`lib/Name/src/Name.cpp`). PlatformIO compiles them by itself. Empty for now. | yes |
| `test/` | Unit tests you run with `pio test`. Empty for now. | yes |
| `.pio/` | **Generated.** The build output (`firmware.bin`) and the libraries PlatformIO downloaded for `lib_deps`. Safe to delete: the next Build makes it again. | no |
| `.vscode/` | Generated VS Code settings for this project (the C++ include paths, the recommended extension). | no (mostly) |
| `.gitignore` | Tells git to skip `.pio/` and similar. | yes |

What happens when you press the buttons in the blue bar:

```text
Build   platformio.ini ──▶ downloads the platform, toolchain and lib_deps (first time only, into C:\Users\<you>\.platformio)
                       ──▶ compiles src/ + lib/ ──▶ .pio/build/<env>/firmware.bin
Upload  firmware.bin ──▶ the board, over the USB-to-serial port (esptool)
Monitor the board's Serial output ──▶ the terminal in VS Code, at monitor_speed
```

The toolchains and platforms are stored once in `C:\Users\<you>\.platformio` and shared by all your projects; only each
project's libraries and build output live in its own `.pio/`.

## Wiring (read this before you power the board)

**"A18" is the wrong pin.** In Arduino code `A18` means **GPIO19**. That pin has two problems:
- it is an **ADC2** pin, and ADC2 stops working while Wi-Fi is on, so the reading would be wrong or zero;
- it is also the **USB D- line** of the board, so a sensor on it can break the upload and the USB connection.

Use **GPIO1** (printed `1` next to the pin; Arduino name `A0`). It is an ADC1 pin, so it keeps working with Wi-Fi.
The program refuses to build if `GAS_PIN` is not an ADC1 pin (GPIO1 to 10).

**Use a voltage divider.** The MQ-135 module is powered by 5 V, so its AO output can go up to 5 V. The ESP32 pin accepts
at most 3.3 V and can be damaged by more. Two 10 k resistors in series make 20 k; with the 10 k above it, the pin gets 2/3 of the voltage:

```text
MQ-135 module                       ESP32-S3 board
VCC ───────────────────────────────  5V
GND ───────────────────────────────  GND
AO ──── 10 kΩ ────┬─────────────────  GPIO1
                  └── 10 kΩ ── 10 kΩ ── GND
```

Leave the module's DO pin unconnected (it is a 5 V on/off output). The program reads AO. Switch the board off when you move wires.

## Run it

1. Copy `src/config.example.h` to `src/config.h`. Put in your Wi-Fi name and password (2.4 GHz router).
2. **Build** (the check mark), **Upload** (the arrow), **Monitor** (the plug). Use the UART USB port: the monitor shows text only through it.
3. The LED stays **on** for 70 seconds (60 s warm-up, 10 s measuring clean air). Keep the sensor in clean air, away from smoke.
4. Then the LED goes **off**: clean air. The monitor prints one line a second:

```text
Wi-Fi connected, signal -52 dBm. Open http://192.168.1.37/ on a phone or PC on the same Wi-Fi.
Baseline (clean air) = 1180 counts. Watching: gas is ON above 1330.
gas 1182  baseline 1180  above    +2  clean
gas 1650  baseline 1180  above  +470  GAS
```

5. Bring a smoke source or an alcohol swab near the sensor (do not touch it). The reading rises, and the LED **blinks fast**. Move it away:
   the reading falls slowly and the LED goes off.
6. Open the address from the monitor on your phone. The page shows the same numbers once a second.

## Tune it

- `DELTA_ON` (150) is how far above clean air counts as gas. Watch the `above` column. If the LED blinks by itself, raise it; if smoke does not trigger it, lower it.
- `DELTA_OFF` (75) is lower on purpose. Try making it equal to `DELTA_ON` and see the LED flicker near the line: that is why hysteresis exists.
- `WARMUP_MS` (60 s) is short, to try it quickly. The datasheet wants minutes to hours of heating before the numbers are stable.

## Limits you should know

- The MQ-135 reacts to smoke, ammonia, alcohol, CO2 and more. It cannot tell cigarette smoke from other gases. It only says "the air changed".
- The reading drifts with temperature, humidity and the heater's age. The baseline is measured once after each start: restart in clean air to measure it again.
