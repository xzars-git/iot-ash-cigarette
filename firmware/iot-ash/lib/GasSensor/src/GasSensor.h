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
  /** pin: an ADC1 pin (GPIO1 to 10). onAbove / offBelow: thresholds in ADC counts (0 to 4095), offBelow < onAbove. */
  GasSensor(int pin, int onAbove, int offBelow, unsigned long warmUpMs);

  /** Call once in setup(): sets the ADC to 12 bits and a 0 to 3.1 V range. */
  void begin();

  /** Call every loop(): takes a reading about every 50 ms and updates the answer. Returns at once, never waits. */
  void update();

  /** True once the warm-up time has passed since power-up. */
  bool isWarmedUp() const;

  /** True while gas is detected (always false during the warm-up). */
  bool isGasDetected() const { return detected_; }

  /** The smoothed reading in ADC counts (0 to 4095). */
  int reading() const { return static_cast<int>(average_ + 0.5f); }

 private:
  int pin_;
  int onAbove_;
  int offBelow_;
  unsigned long warmUpMs_;
  unsigned long lastSampleMs_ = 0;
  float average_ = 0;
  bool firstReading_ = true;
  bool detected_ = false;
};
