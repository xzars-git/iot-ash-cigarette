# Ash Sweeper Bot: Shopping List (with reasons)

Ordered on Shopee on 2026-12-16: 30 products from 6 Bandung shops (Doublepow ships from its official store).
Status: being packed, ships by 16-17 Dec 2026.

## 1. Robot brain and camera

| Item | Shop | Qty | Price | Why I need it |
|---|---|---|---|---|
| ESP32-S3 WROOM N16R8 CAM, variant OV5640 | CNC STORE | 1 | Rp 228,500 | The robot's eye + brain: camera confirms the ash up close, Wi-Fi/MQTT, and enough pins for motors, servo and sensors. PSRAM helps with images and on-device AI later. |

## 2. Movement

| Item | Shop | Qty | Price | Why I need it |
|---|---|---|---|---|
| 2WD smart car chassis kit | CNC STORE | 1 | Rp 84,500 | Ready-made body: 2-layer acrylic, 2 TT motors, 2 wheels, caster, battery case. No custom chassis needed. |
| DRV8833 motor driver | CNC STORE | 1 | Rp 9,000 | The ESP32 pins can't power motors. This module drives the 2 wheel motors (speed + direction). |
| MPU6050 gyro + accelerometer | CNC STORE | 1 | Rp 59,500 | Knows the robot's heading (accurate turns) and stops the motors if the robot is lifted or tipped. |
## 3. Cleaning mechanism

| Item | Shop | Qty | Price | Why I need it |
|---|---|---|---|---|
| Servo MG90S, 180°, half metal gear | CNC STORE | 1 | Rp 34,000 | Swings the broom arm that pulls ash into the fixed dustpan. 180° type holds an exact angle; metal gears survive repeated sweeping. |
| Broom head, dustpan, microfiber pad | DIY / 3D print | 1 | ~Rp 10-15k | Broom = small brush; dustpan = thin plastic or 3D-printed by a friend; microfiber wipes leftover dust. Not in the cart. |

## 4. Safety and edge sensors

| Item | Shop | Qty | Price | Why I need it |
|---|---|---|---|---|
| TCRT5000 IR module | bustanrobot | 3 | Rp 25,500 | Point down at the table: front-left + front-right detect the table edge; the 3rd is for the rear or a spare. Robot stops before falling. |

## 5. Room and battery sensors (read by the scheduler)

| Item | Shop | Qty | Price | Why I need it |
|---|---|---|---|---|
| AHT20 + BMP280 | CNC STORE | 1 | Rp 23,000 | Desk temperature, humidity and air pressure for the dashboard (I2C). Mounted at the front edge, away from warm parts. |
| MQ-135 gas sensor | CNC STORE | 1 | Rp 18,600 | Detects cigarette smoke / air quality → "smoking session" → cooldown timer → cleaning. |
| MOSFET module, variant D4184 | CNC STORE | 1 | Rp 10,200 | Switches the MQ-135 heater (~150mA) on only when measuring, so the battery lasts days instead of hours. |
| INA219 current/voltage sensor | CNC STORE | 1 | Rp 31,900 | Real battery % on the dashboard and energy used per cleaning. |

## 6. Power

| Item | Shop | Qty | Price | Why I need it |
|---|---|---|---|---|
| Battery Shield V3, 2 slots | CNC STORE | 1 | Rp 74,200 | Holds 2× 18650, charges them over USB, and gives 5V for the S3, servo, driver and sensors. Has its own on/off switch. |
| Doublepow 18650 3.7V 1200mAh | Doublepow Official | 2 | Rp 39,800 | Genuine cells (Mall ORI). In parallel ≈ 2400mAh, enough for video streaming + motors. |

## 7. Wiring and learning parts

| Item | Shop | Qty | Price | Why I need it |
|---|---|---|---|---|
| Jumper 20 cm, Male to Male | CNC STORE | 1 | Rp 12,300 | Breadboard-to-breadboard connections. |
| Jumper 20 cm, Male to Female | CNC STORE | 1 | Rp 10,200 | Breadboard ↔ module pins. |
| Jumper 20 cm, Female to Female | CNC STORE | 1 | Rp 10,200 | On the robot: S3 pins ↔ sensor pins directly (both sides have male pins). |
| Breadboard 830P | CNC STORE | 2 | Rp 25,800 | Testing circuits on the desk before mounting them on the robot (2nd one = spare/parallel tests). |
| Breadboard 170P | CNC STORE | 2 | Rp 6,200 | Small power rail on the robot: shares 5V and GND between many modules (2nd = spare). |
| Resistor 10K Ohm (10 pcs) | CNC STORE | 2 | Rp 2,000 | Pull-ups, and the MQ-135 voltage divider (10K + 20K) so its 5V output fits the 3.3V ESP32 pin. |
| Resistor 220 Ohm (10 pcs) | CNC STORE | 2 | Rp 5,000 | The right value for LEDs at 3.3V. |
| Resistor 1K Ohm (10 pcs) | CNC STORE | 2 | Rp 6,000 | Base resistors, dimmer status LEDs, general use. |
| LED 5mm pack, 30 pcs | CNC STORE | 1 | Rp 10,000 | First projects (blink) and status lights on the robot. |

## 8. Tools

| Item | Shop | Qty | Price | Why I need it |
|---|---|---|---|---|
| Soldering iron 936 60W + 4 tips | CNC STORE | 1 | Rp 73,000 | Solder header pins on modules and wires on the TT motors. Adjustable temperature = fewer burned parts. |
| Solder wire 0.8 mm, 100 g | Lex Garage | 1 | Rp 29,800 | The metal that makes the joints (the paste is not solder). |
| Rosin solder paste 50 g | CNC STORE | 1 | Rp 12,500 | Flux: makes solder flow and joints clean. (Not the acid "stainless" flux.) |
| Solder wick 1.5 mm | CNC STORE | 1 | Rp 15,000 | Removes solder when a joint goes wrong. |
| Multimeter DT-9205A | CNC STORE | 1 | Rp 137,500 | Check 18650 polarity, battery voltage and short circuits before powering anything. |
| Hot glue gun 20W + 5 sticks | Sukses Jaya Tools | 1 | Rp 30,000 | Mount the servo, camera, dustpan and broom. |
| Screwdriver set 24 in 1 | Lex Garage | 1 | Rp 34,800 | Chassis screws and module terminals. |
| Double tape 3 cm × 1 m | Lex Garage | 1 | Rp 14,800 | Fix the battery shield and sensors to the acrylic. || Cable ties 2.5 × 100 mm, 100 pcs | surgaperabot | 2 | Rp 7,600 | Keep wires away from the wheels and the broom. |

## Paid (order totals, with shipping and vouchers)

| | Amount |
|---|---|
| CNC STORE BANDUNG | Rp 902,502 |
| Lex Garage | Rp 62,484 |
| Doublepow Official | Rp 39,951 |
| Sukses Jaya Tools | Rp 30,112 |
| bustanrobot | Rp 20,476 |
| surgaperabot | Rp 6,104 |
| **Total** | **Rp 1,061,629** |

## When the parts arrive
1. Check every package against this list
2. Measure each 18650 with the multimeter (3.6-4.2 V) and check polarity before using the shield
3. Cutter: use one from home (not ordered)
4. Broom, dustpan, microfiber: DIY or 3D print with a friend

## Questions for my embedded-systems friend
- Can you check my power plan? (Battery Shield 5V → S3, servo, DRV8833, MQ-135; does the shield cut 5V in deep sleep?)
- Is low-side switching of the MQ-135 with the D4184 module OK?
- Which ESP32-S3 CAM pins are free after the camera (for DRV8833, servo, I2C, 3× IR, MQ-135 ADC)?
- Can you watch my first soldering joints?
