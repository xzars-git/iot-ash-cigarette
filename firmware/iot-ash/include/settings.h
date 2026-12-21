/**
 * The numbers you tune for THIS project. Change them here, upload, and watch the serial monitor.
 * The gas thresholds are in ADC counts (0 to 4095): read what the monitor prints in clean air, then choose them.
 */
#pragma once

#include <StatusLed.h>   // for the Rgb colour type

constexpr unsigned long WARM_UP_MS = 60000;   // the sensor's heater needs time before its readings settle (the datasheet says far longer)
constexpr int GAS_ON_ABOVE = 400;             // the reading goes above this: gas detected, the LED blinks
constexpr int GAS_OFF_BELOW = 300;            // the reading falls below this: gas gone. Lower than GAS_ON_ABOVE on purpose, so the LED does not flicker
constexpr unsigned long BLINK_MS = 150;       // the LED changes state this often while gas is detected
constexpr unsigned long SEND_MS = 2000;       // one reading goes to the server this often

// The gas replay: the camera always remembers the last seconds; a gas alarm saves the lead-up and the seconds after it.
constexpr int CLIP_FPS = 10;                       // pictures per second in the clip
constexpr int CLIP_BEFORE_S = 3;                   // seconds before the alarm (the sensor reacts late: the cause is in these)
constexpr int CLIP_AFTER_S = 2;                    // seconds after the alarm
constexpr size_t CLIP_SLOT_BYTES = 48 * 1024;      // the biggest picture kept (a 640x480 JPEG is usually 15 to 35 KB)
constexpr int JPEG_QUALITY = 15;                   // 10 sharp and big ... 30 soft and small
constexpr unsigned long CLIP_COOLDOWN_MS = 60000;  // after a clip, the next alarm within this time is ignored (a clip is 2 MB)

// Colours: red, green, blue, 0 to 255 each. The LED is very bright, so these are dim. Tune them by eye.
constexpr Rgb COLOR_GAS = {120, 0, 0};        // bright red: it stands out from the dim blue and from off
constexpr Rgb COLOR_WARMING_UP = {0, 0, 30};  // dim blue while the sensor warms up
