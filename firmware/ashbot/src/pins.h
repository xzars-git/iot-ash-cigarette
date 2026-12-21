/**
 * Which GPIO each part is wired to. The one place for pin numbers; docs/pin-map.md explains every choice
 * (which pins the camera, the PSRAM and the strapping use, and why these 11 are free).
 *
 * Not used yet by main.cpp: the first program only needs Wi-Fi and MQTT. The motor, servo and sensor steps include this file.
 * Check the numbers against the silkscreen of your own board before you wire.
 */
#pragma once

// The small on-board LED labelled IO2 (no wiring). It is also the front-left edge sensor's pin below: while that sensor is
// not wired this is harmless. When it is wired, the status LED moves (an LED on a breadboard: GPIO14 through 220 ohm to GND).
constexpr int PIN_STATUS_LED = 2;

// DRV8833: two inputs per motor. Each needs a 10 k pull-down so the motor is off while the chip boots.
constexpr int PIN_MOTOR_LEFT_FWD = 41;   // AIN1
constexpr int PIN_MOTOR_LEFT_REV = 42;   // AIN2
constexpr int PIN_MOTOR_RIGHT_FWD = 47;  // BIN1
constexpr int PIN_MOTOR_RIGHT_REV = 21;  // BIN2

constexpr int PIN_SERVO = 14;            // MG90S signal, 50 Hz PWM

constexpr int PIN_I2C_SDA = 38;          // MPU6050 0x68, AHT20 0x38, BMP280 0x76/0x77, INA219 0x40
constexpr int PIN_I2C_SCL = 39;

constexpr int PIN_GAS_ANALOG = 1;        // MQ-135 AO through a 10 k / 20 k divider; ADC1 works while Wi-Fi is on
constexpr int PIN_GAS_HEATER = 40;       // D4184 MOSFET gate: the heater is on only while measuring

constexpr int PIN_EDGE_LEFT = 2;         // TCRT5000 DO, front left
constexpr int PIN_EDGE_RIGHT = 3;        // TCRT5000 DO, front right (GPIO3 is a strapping pin: input only)
