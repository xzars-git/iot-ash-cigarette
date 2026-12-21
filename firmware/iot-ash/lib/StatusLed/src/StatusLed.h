/**
 * StatusLed: one LED that can be on, off, or blinking.
 *
 * Blinking needs update() to be called in every loop(): the LED compares the clock with its last toggle and flips when
 * it is time. It never waits, so the rest of the program keeps running (a delay() would freeze everything else).
 */
#pragma once

class StatusLed {
 public:
  explicit StatusLed(int pin) : pin_(pin) {}

  /** Call once in setup(): makes the pin an output and turns the LED off. */
  void begin();

  /** Solid on. Safe to call every loop(): it does nothing if the LED is already on. */
  void turnOn();

  /** Off. Safe to call every loop(). */
  void turnOff();

  /** Blink: on for `halfPeriodMs`, off for `halfPeriodMs`, until turnOn() or turnOff(). Safe to call every loop(). */
  void blink(unsigned long halfPeriodMs);

  /** Call every loop(): does the toggling while blinking. */
  void update();

 private:
  enum class Mode { OFF, ON, BLINK };
  void write(bool lit);

  int pin_;
  Mode mode_ = Mode::OFF;
  unsigned long halfPeriodMs_ = 0;
  unsigned long lastToggleMs_ = 0;
  bool lit_ = false;
};
