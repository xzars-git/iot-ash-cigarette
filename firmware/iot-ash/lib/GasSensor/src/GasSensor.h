/**
 * GasSensor: reads an MQ-135 (or any analog gas sensor) and says "gas detected", and whether the sensor works at all.
 *
 * It lives in lib/ because it is a reusable part: the robot project can copy this folder and use it unchanged. That is why it
 * knows nothing about this project's pins or numbers: you give them to the constructor.
 *
 * How it decides "gas": an absolute number would be wrong tomorrow (the same sensor reads differently with the room, the weather
 * and its age), so it measures what clean air reads and watches for a RISE above that.
 *     warm-up       the heater needs time before the readings settle: no alarm yet
 *     calibration   then `baselineMs` of clean air are averaged into the baseline
 *     watching      gas is "detected" when the smoothed reading goes `riseOn` counts above the baseline, and "gone" when it falls
 *                   back below `riseOff` above it. Two numbers (hysteresis) keep the answer from flipping when the reading sits near
 *                   one line. While there is no gas, the baseline follows the reading very slowly, so slow drift is not an alarm.
 * Make riseOn small (20 to 30) to test: breathing on the sensor is enough. Use 100 or more in real use.
 *
 * How it decides "working": a reading outside [validMin, validMax] (an unplugged or unpowered sensor reads about 0, a short reads about
 * 4095) means the sensor is not working, but only after it has stayed that way for `faultHoldMs`, and it is working again only after
 * the same time inside the range: so noise at the edge cannot make the answer flap. A pin left floating can still read a believable
 * number, so this catches the clear cases only.
 */
#pragma once

class GasSensor {
 public:
  /** pin: an ADC1 pin (GPIO1 to 10). riseOn / riseOff: counts above the baseline that switch the alarm on / off (riseOff < riseOn).
   * warmUpMs: heater warm-up. baselineMs: how long clean air is measured after it. validMin / validMax: the range a working sensor
   * stays inside. faultHoldMs: how long a reading must be outside (or back inside) that range before the answer changes. */
  GasSensor(int pin, int riseOn, int riseOff, unsigned long warmUpMs, unsigned long baselineMs, int validMin, int validMax,
            unsigned long faultHoldMs);

  /** Call once in setup(): sets the ADC to 12 bits and a 0 to 3.1 V range. */
  void begin();

  /** Call every loop(): takes a reading about every 50 ms and updates the answers. Returns at once, never waits. */
  void update();

  /** True once the warm-up time has passed since power-up. */
  bool isWarmedUp() const;

  /** True once the clean-air baseline has been measured (the alarm can only work after that). */
  bool isCalibrated() const { return calibrated_; }

  /** True while gas is detected (always false during the warm-up and the calibration, and while the sensor is not working). */
  bool isGasDetected() const { return detected_; }

  /** False when the reading has been outside the valid range for the hold time. True from the start until proven otherwise. */
  bool isWorking() const { return working_; }

  /** The newest single ADC reading, not smoothed: the raw number, for finding out what the sensor really does. */
  int rawSample() const { return rawSample_; }

  /** An ESTIMATE of the gas level in ppm, or -1 until the clean-air baseline exists. It is the datasheet curve of the MQ-135 for CO2
   * (clean air counts as 400 ppm), so it is only a rough, relative number: another gas (a lighter's butane) reads differently on this curve. */
  float ppm() const;

  /** Why the sensor is "not working": "below_min" (reading under the valid range), "above_max", or "" while it works. */
  const char *faultReason() const;

  /** The smoothed reading in ADC counts (0 to 4095), and the clean-air baseline (0 until calibrated). */
  int reading() const { return static_cast<int>(average_ + 0.5f); }
  int baseline() const { return static_cast<int>(baseline_ + 0.5f); }

 private:
  void trackValidity(unsigned long now);
  void trackGas(unsigned long now);

  int pin_;
  int riseOn_;
  int riseOff_;
  unsigned long warmUpMs_;
  unsigned long baselineMs_;
  int validMin_;
  int validMax_;
  unsigned long faultHoldMs_;
  unsigned long lastSampleMs_ = 0;
  float average_ = 0;
  int rawSample_ = 0;
  bool firstReading_ = true;
  float baseline_ = 0;
  float baselineSum_ = 0;
  unsigned baselineCount_ = 0;
  bool calibrated_ = false;
  bool detected_ = false;
  bool working_ = true;
  unsigned long changeSinceMs_ = 0;   // when the reading first disagreed with `working_` (0 = it agrees)
};
