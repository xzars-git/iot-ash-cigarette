#include "StatusLed.h"

#include <Arduino.h>

namespace {
constexpr Rgb DARK = {0, 0, 0};
}

void StatusLed::show(Rgb color) {
  lit_ = color.r != 0 || color.g != 0 || color.b != 0;
  rgbLedWrite(pin_, color.r, color.g, color.b);   // one pin carries all three colours to the WS2812 as a timed pulse train
}

void StatusLed::begin() {
  show(DARK);
}

void StatusLed::turnOn(Rgb color) {
  const bool same = mode_ == Mode::ON && color.r == color_.r && color.g == color_.g && color.b == color_.b;
  if (!same) {
    mode_ = Mode::ON;
    color_ = color;
    show(color);
  }
}

void StatusLed::turnOff() {
  if (mode_ != Mode::OFF) {
    mode_ = Mode::OFF;
    show(DARK);
  }
}

void StatusLed::blink(Rgb color, unsigned long halfPeriodMs) {
  halfPeriodMs_ = halfPeriodMs;
  color_ = color;
  if (mode_ != Mode::BLINK) {
    mode_ = Mode::BLINK;
    lastToggleMs_ = millis();
    show(color);   // start with the LED on, so a short gas event is visible at once
  }
}

void StatusLed::update() {
  if (mode_ == Mode::BLINK && millis() - lastToggleMs_ >= halfPeriodMs_) {   // unsigned subtraction survives the 50-day millis() wrap
    lastToggleMs_ = millis();
    show(lit_ ? DARK : color_);
  }
}
