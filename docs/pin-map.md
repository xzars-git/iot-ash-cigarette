# Pin map: ESP32-S3 N16R8 CAM

Status: **proposed**, 2026-12-21. It comes from the Freenove ESP32-S3 pinout in `references/esp32-s3-cam-board/`.
Your board is the CNC STORE "ESP32-S3 WROOM N16R8 CAM OV5640". Its camera pins match the Freenove layout, but
**check the numbers printed next to the pin headers of your own board** before you wire anything.
There is no `pins.h` yet: `firmware/iot-ash/src/main.cpp` sets its own two pins (the gas sensor on GPIO1, the LED on GPIO2, the same as below). When the robot firmware grows, the map becomes a `pins.h` there.

**Arduino pin names:** `A0` to `A19` are GPIO1 to GPIO20 on the ESP32-S3, so `A18` is **GPIO19** (the USB D- line, and an ADC2 pin that does not work with Wi-Fi). Always write the GPIO number.

## 1. Pins you cannot use

| GPIO | Why |
|---|---|
| 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 15, 16, 17, 18 | The OV5640 camera (14 pins). They stay free of other wires so the robot camera can be used later. |
| 35, 36, 37 | The 8 MB octal PSRAM of the N16R8 module. Using them can crash the chip. |
| 19, 20 | Native USB (D- and D+). |
| 43, 44 | UART0: the serial monitor on the second USB-C port. |
| 0, 3, 45, 46 | Strapping pins: read at boot. 3 is allowed as an input only (see the table). The others stay unused. |
| 48 | The on-board RGB LED. |

## 2. The assignment

11 pins, none of them strapping except GPIO3 (an input).

| Function | Part pin | GPIO | Notes |
|---|---|---|---|
| Left motor, forward | DRV8833 AIN1 | 41 | PWM. A **10 k pull-down** to GND keeps the motor off while the chip boots. |
| Left motor, reverse | DRV8833 AIN2 | 42 | PWM. 10 k pull-down. |
| Right motor, forward | DRV8833 BIN1 | 47 | PWM. 10 k pull-down. |
| Right motor, reverse | DRV8833 BIN2 | 21 | PWM. 10 k pull-down. |
| Broom servo | MG90S signal (orange) | 14 | 50 Hz PWM. Power from 5 V, never from a GPIO. |
| I2C data | SDA of MPU6050, AHT20+BMP280, INA219 | 38 | One shared bus. The modules bring their own pull-ups. |
| I2C clock | SCL of the same four modules | 39 | Addresses: MPU6050 `0x68`, AHT20 `0x38`, BMP280 `0x76` or `0x77`, INA219 `0x40`. |
| Gas, analog | MQ-135 AO through a divider | 1 | ADC1: it keeps working while Wi-Fi is on (ADC2 does not). |
| Gas heater switch | D4184 MOSFET gate | 40 | Switches the MQ-135 heater (about 150 mA) only while measuring. |
| Edge sensor, front left | TCRT5000 DO | 2 | Digital input. |
| Edge sensor, front right | TCRT5000 DO | 3 | Digital input. GPIO3 is a strapping pin, but a plain input is fine here. |

Not wired: the third TCRT5000 (rear or spare). The next free pins would be GPIO46 (strapping) and GPIO48 (the RGB LED).
GPIO38, 39 and 40 are the pins of the SD card slot, so the SD slot cannot be used while the robot runs.

## 3. Power

| Rail | Where it comes from | Who uses it |
|---|---|---|
| 5 V | Battery Shield V3 | S3 board `5V` pin, DRV8833 `VM`, servo, MQ-135 |
| 3.3 V | S3 board `3V3` pin | I2C modules, the TCRT5000 modules, DRV8833 logic if the module wants it |
| GND | one common ground | everything, **connected together** |

Rules:
- **The MQ-135 output can reach 5 V.** Feed GPIO1 through a divider: AO, then 10 k, then GPIO1, and from GPIO1 two 10 k in series to GND. That gives 2/3 of the voltage.
- **The motors can pull the 5 V rail down** when they start, and the S3 then resets (brown-out). Watch for it in the first motor test. If it happens, say so: the fix is a capacitor close to the DRV8833, or a separate supply for the motors.
- Check that the DRV8833 `nSLEEP` pin is high (many modules tie it high already). Read the silkscreen.
- The D4184 module has more terminals than three. Wire it from its silkscreen and check the switching with the multimeter first. The MQ-135 heater goes on the **ground side** (low-side switch).

## 4. Before the first power-up

1. Each 18650 reads 3.6 to 4.2 V on the multimeter.
2. The battery polarity matches the markings on the shield.
3. No short between 5 V and GND (multimeter in continuity mode, shield switched off).
4. Wire the motors, the servo and the sensors **one group at a time**. After each group, run its test (the gas sensor group already has one: `firmware/iot-ash/README.md`).
