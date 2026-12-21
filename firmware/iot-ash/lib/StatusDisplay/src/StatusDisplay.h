/**
 * StatusDisplay: tells you the state of the whole board with one RGB LED, by colour and by blinking.
 *
 *     everything works   the LED cycles through one SOLID colour per part, one colour a second (camera white, gas yellow, ...)
 *     a part is broken   the LED BLINKS that part's colour (if several are broken, it takes turns between them)
 *     warming up         (all else fine) the LED blinks SLOWLY in the warm-up colour: the gas sensor is not ready, do not trust it yet
 *     gas alarm          the LED blinks fast in the alarm colour, over everything else
 *
 * So a steady colour cycle means "all fine", and a blinking colour tells you which part to look at, without a screen.
 * It decides what to show and tells a StatusLed to show it. Call update() in every loop(): it returns at once.
 */
#pragma once

#include <StatusLed.h>

/** One part of the board: its colour, and whether it works now. */
struct PartStatus {
  Rgb color;
  bool ok;
};

class StatusDisplay {
 public:
  /** slotMs: how long each colour shows in the cycle. faultBlinkMs / alarmBlinkMs: the blink speeds (the alarm is faster).
   * warmColor / warmBlinkMs: the slow blink that means "the sensor is still warming up" (slow, so it is not mistaken for a fault). */
  StatusDisplay(StatusLed &led, unsigned long slotMs, unsigned long faultBlinkMs, unsigned long alarmBlinkMs, Rgb alarmColor, Rgb warmColor,
                unsigned long warmBlinkMs)
      : led_(led), slotMs_(slotMs), faultBlinkMs_(faultBlinkMs), alarmBlinkMs_(alarmBlinkMs), alarmColor_(alarmColor), warmColor_(warmColor),
        warmBlinkMs_(warmBlinkMs) {}

  /** parts: every part with its colour and state. gasAlarm: the gas sensor is over its limit. warmingUp: the gas sensor is not ready
   * yet (heating or measuring clean air). Call every loop(). */
  void update(const PartStatus *parts, int count, bool gasAlarm, bool warmingUp);

 private:
  StatusLed &led_;
  unsigned long slotMs_;
  unsigned long faultBlinkMs_;
  unsigned long alarmBlinkMs_;
  Rgb alarmColor_;
  Rgb warmColor_;
  unsigned long warmBlinkMs_;
};
