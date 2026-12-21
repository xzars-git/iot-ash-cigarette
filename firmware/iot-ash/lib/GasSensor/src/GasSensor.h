/**
 * GasSensor: reads an MQ-135 (or any analog gas sensor) and says "gas detected" or not.
 *
 * It lives in lib/ because it is a reusable part: the robot project can copy this folder and use it unchanged. That is why it
 * knows nothing about this project's pins or numbers: you give them to the constructor.
 *
 * How it decides: the raw reading jitters, so it is smoothed (a moving average). Gas is "detected" when the smoothed reading
 * goes above `onAbove`, and "gone" only when it falls below `offBelow`. Two thresholds (hysteresis) keep the answer from
 * flipping back and forth when the reading sits near one line. Before the warm-up ends, it always answers "no gas".
 */
#pragma once

class GasSensor {
 public:
  /** pin: an ADC1 pin (GPIO1 to 10). onAbove / offBelow: thresholds in ADC counts (0 to 4095), offBelow < onAbove.
   * validMin / validMax: the range a working sensor stays inside (a reading outside it means no sensor, or a short). */
  GasSensor(int pin, int onAbove, int offBelow, unsigned long warmUpMs, int validMin, int validMax);

  /** Call once in setup(): sets the ADC to 12 bits and a 0 to 3.1 V range. */
  void begin();

  /** Call every loop(): takes a reading about every 50 ms and updates the answer. Returns at once, never waits. */
  void update();

  /** True once the warm-up time has passed since power-up. */
  bool isWarmedUp() const;

  /** True while gas is detected (always false during the warm-up). */
  bool isGasDetected() const { return detected_; }

  /** False when the reading sits outside the valid range: the sensor is unplugged, its wire is loose to ground, or it is shorted.
   * A pin left floating can still read a believable number, so this catches the clear cases only. True before the first reading. */
  bool isWorking() const { return firstReading_ || (average_ >= validMin_ && average_ <= validMax_); }

  /** The smoothed reading in ADC counts (0 to 4095). */
  int reading() const { return static_cast<int>(average_ + 0.5f); }

 private:
  int pin_;
  int onAbove_;
  int offBelow_;
  unsigned long warmUpMs_;
  int validMin_;
  int validMax_;
  unsigned long lastSampleMs_ = 0;
  float average_ = 0;
  bool firstReading_ = true;
  bool detected_ = false;
};
