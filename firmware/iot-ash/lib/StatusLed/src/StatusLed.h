/**
 * StatusLed: the board's RGB LED (a WS2812: one pin, any colour) that can be on, off, or blinking in a colour.
 *
 * Blinking needs update() to be called in every loop(): the LED compares the clock with its last toggle and flips when
 * it is time. It never waits, so the rest of the program keeps running (a delay() would freeze everything else).
 */
#pragma once

#include <stdint.h>

/** A colour as red, green, blue, each 0 to 255. The LED is very bright at 255: 30 to 120 is plenty. */
struct Rgb {
  uint8_t r;
  uint8_t g;
  uint8_t b;
};

class StatusLed {
 public:
  explicit StatusLed(int pin) : pin_(pin) {}

  /** Call once in setup(): turns the LED off. */
  void begin();

  /** Solid `color`. Safe to call every loop(): it only writes to the LED when something changed. */
  void turnOn(Rgb color);

  /** Off. Safe to call every loop(). */
  void turnOff();

  /** Blink `color`: on for `halfPeriodMs`, off for `halfPeriodMs`, until turnOn() or turnOff(). Safe to call every loop(). */
  void blink(Rgb color, unsigned long halfPeriodMs);

  /** Call every loop(): does the toggling while blinking. */
  void update();

 private:
  enum class Mode { OFF, ON, BLINK };
  void show(Rgb color);

  int pin_;
  Mode mode_ = Mode::OFF;
  Rgb color_ = {0, 0, 0};
  unsigned long halfPeriodMs_ = 0;
  unsigned long lastToggleMs_ = 0;
  bool lit_ = false;
};
