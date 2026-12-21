/**
 * The numbers you tune for THIS project. Change them here, upload, and watch the serial monitor.
 * The gas numbers are in ADC counts (0 to 4095).
 */
#pragma once

#include <StatusLed.h>   // for the Rgb colour type

// ---- the gas sensor ----
// The alarm works on the RISE above clean air, which the board measures itself after the warm-up (so it works in any room, on any day).
constexpr unsigned long WARM_UP_MS = 60000;       // the sensor's heater needs time before its readings settle (the datasheet says far longer)
constexpr unsigned long GAS_BASELINE_MS = 10000;  // then this long of clean air is measured: keep the sensor in clean air meanwhile
constexpr int GAS_RISE_ON = 150;   // the alarm goes on when the reading is this far above clean air. Your sensor reads about 950 in clean air and
                                   // drifts by 30 to 40 counts; a lighter's gas goes to 1700 and more. 25 (the old test value) alarmed all the time.
constexpr int GAS_RISE_OFF = 75;   // the alarm goes off when the reading is back within this of clean air (lower than GAS_RISE_ON on purpose)
constexpr int GAS_VALID_MIN = 20;  // a reading below this (the sensor unplugged or unpowered) or above GAS_VALID_MAX (a short)
constexpr int GAS_VALID_MAX = 4000;   // counts as "the gas sensor is not working"
constexpr unsigned long GAS_FAULT_HOLD_MS = 3000;   // ... once it stays that way this long (and the same time back inside to be working again)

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
constexpr Rgb COLOR_WARMING = {90, 25, 0};       // orange: the gas sensor is still warming up (slow blink)
constexpr unsigned long WARM_BLINK_MS = 500;     // blink speed while warming up: slow, so it is not mistaken for a fault
// Colours are red, green, blue, 0 to 255 each. The LED is very bright, so these are dim. Tune them by eye.

// ---- what is sent to the server ----
// A CHANGE (the gas alarm on or off, a part breaking or working again) is sent AT ONCE. These are only the routine intervals in between.
constexpr unsigned long REPORT_QUIET_MS = 30000;   // routine: one reading and one status every 30 seconds
constexpr unsigned long REPORT_ALARM_MS = 5000;    // during a gas alarm: a reading this often, so the graph follows the event

// ---- the gas replay: the camera always remembers the last seconds; a gas alarm saves the lead-up and the seconds after it ----
constexpr int CLIP_FPS = 5;                        // pictures per second in the clip (5: half the work and heat of 10, and a clip a third the size)
constexpr int CLIP_BEFORE_S = 3;                   // seconds before the alarm (the sensor reacts late: the cause is in these)
constexpr int CLIP_AFTER_S = 2;                    // seconds after the alarm
constexpr size_t CLIP_SLOT_BYTES = 48 * 1024;      // the biggest picture kept (a 640x480 JPEG is usually 15 to 35 KB)
constexpr int JPEG_QUALITY = 15;                   // 10 sharp and big ... 30 soft and small
constexpr unsigned long CLIP_COOLDOWN_MS = 300000; // after a clip, the next alarm within this time is ignored (5 minutes: less heat, less traffic)

// ---- heat: a cooler board lives longer ----
constexpr int CPU_MHZ = 160;                       // 240 is the default. 160 is plenty for this program and runs clearly cooler.
constexpr int CAMERA_XCLK_MHZ = 10;                // the camera's clock: 20 is the default; 10 makes the sensor run slower and cooler
