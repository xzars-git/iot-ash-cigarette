/**
 * StatusDisplay: tells you the state of the whole board with one RGB LED, by colour and by blinking.
 *
 *     everything works   the LED cycles through one SOLID colour per part, one colour a second (camera white, gas yellow, ...)
 *     a part is broken   the LED BLINKS that part's colour (if several are broken, it takes turns between them)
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
  /** slotMs: how long each colour shows in the cycle. faultBlinkMs / alarmBlinkMs: the blink speeds (the alarm is faster). */
  StatusDisplay(StatusLed &led, unsigned long slotMs, unsigned long faultBlinkMs, unsigned long alarmBlinkMs, Rgb alarmColor)
      : led_(led), slotMs_(slotMs), faultBlinkMs_(faultBlinkMs), alarmBlinkMs_(alarmBlinkMs), alarmColor_(alarmColor) {}

  /** parts: every part with its colour and state. gasAlarm: the gas sensor is over its limit. Call every loop(). */
  void update(const PartStatus *parts, int count, bool gasAlarm);

 private:
  StatusLed &led_;
  unsigned long slotMs_;
  unsigned long faultBlinkMs_;
  unsigned long alarmBlinkMs_;
  Rgb alarmColor_;
};
