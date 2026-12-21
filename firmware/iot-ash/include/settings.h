/**
 * The numbers you tune for THIS project. Change them here, upload, and watch the serial monitor.
 * The gas thresholds are in ADC counts (0 to 4095): read what the monitor prints in clean air, then choose them.
 */
#pragma once

#include <StatusLed.h>   // for the Rgb colour type

// ---- the gas sensor ----
constexpr unsigned long WARM_UP_MS = 60000;   // the sensor's heater needs time before its readings settle (the datasheet says far longer)
constexpr int GAS_ON_ABOVE = 400;             // the reading goes above this: gas alarm (red, blinking fast)
constexpr int GAS_OFF_BELOW = 300;            // the reading falls below this: alarm over. Lower than GAS_ON_ABOVE on purpose, so the LED does not flicker
constexpr int GAS_VALID_MIN = 20;             // a reading below this (a wire to ground, no sensor) or above GAS_VALID_MAX (a short)
constexpr int GAS_VALID_MAX = 4000;           // counts as "the gas sensor is not working"

// ---- what the LED shows ----
// All fine: a SOLID colour per part, one second each, in this order: camera, gas sensor, Wi-Fi, server, then again.
// A part is broken: the LED BLINKS that part's colour fast (several broken parts take turns). Gas alarm: red, the same fast blink, over everything.
// The colour says which: red is the gas alarm, white / yellow / blue / purple is a broken camera / gas sensor / Wi-Fi / server link.
constexpr unsigned long STATUS_SLOT_MS = 1000;   // how long each colour shows in the cycle
constexpr unsigned long FAULT_BLINK_MS = 120;    // blink speed of a broken part (fast, so it is noticed)
constexpr unsigned long ALARM_BLINK_MS = 120;    // blink speed of the gas alarm
constexpr Rgb COLOR_CAMERA = {60, 60, 60};       // white
constexpr Rgb COLOR_GAS_SENSOR = {80, 55, 0};    // yellow
constexpr Rgb COLOR_WIFI = {0, 0, 90};           // blue
constexpr Rgb COLOR_SERVER = {60, 0, 80};        // purple
constexpr Rgb COLOR_ALARM = {130, 0, 0};         // red
// Colours are red, green, blue, 0 to 255 each. The LED is very bright, so these are dim. Tune them by eye.

// ---- what is sent to the server ----
constexpr unsigned long REPORT_QUIET_MS = 3600000;   // all quiet: one reading and one status per hour
constexpr unsigned long REPORT_ACTIVE_MS = 2000;     // during a gas alarm or a broken part: a reading this often

// ---- the gas replay: the camera always remembers the last seconds; a gas alarm saves the lead-up and the seconds after it ----
constexpr int CLIP_FPS = 10;                       // pictures per second in the clip
constexpr int CLIP_BEFORE_S = 3;                   // seconds before the alarm (the sensor reacts late: the cause is in these)
constexpr int CLIP_AFTER_S = 2;                    // seconds after the alarm
constexpr size_t CLIP_SLOT_BYTES = 48 * 1024;      // the biggest picture kept (a 640x480 JPEG is usually 15 to 35 KB)
constexpr int JPEG_QUALITY = 15;                   // 10 sharp and big ... 30 soft and small
constexpr unsigned long CLIP_COOLDOWN_MS = 60000;  // after a clip, the next alarm within this time is ignored (a clip is 2 MB)
