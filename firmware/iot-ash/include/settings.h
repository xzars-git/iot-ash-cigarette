/**
 * The numbers you tune for THIS project. Change them here, upload, and watch the serial monitor.
 * The gas thresholds are in ADC counts (0 to 4095): run once, read what the monitor prints in clean air, then choose them.
 */
#pragma once

constexpr unsigned long WARM_UP_MS = 60000;   // the sensor's heater needs time before its readings settle (the datasheet says far longer)
constexpr int GAS_ON_ABOVE = 1200;            // the reading goes above this: gas detected. TUNE ME: clean-air reading + about 300
constexpr int GAS_OFF_BELOW = 1000;           // the reading falls below this: gas gone. Lower than GAS_ON_ABOVE on purpose, so the LED does not flicker
constexpr unsigned long BLINK_MS = 150;       // the LED changes state this often while gas is detected
