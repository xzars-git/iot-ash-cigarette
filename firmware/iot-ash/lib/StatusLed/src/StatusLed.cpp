#include "StatusLed.h"

#include <Arduino.h>

void StatusLed::write(bool lit) {
  lit_ = lit;
  digitalWrite(pin_, lit ? HIGH : LOW);   // a pin is 0 V (LOW) or 3.3 V (HIGH)
}

void StatusLed::begin() {
  pinMode(pin_, OUTPUT);
  write(false);
}

void StatusLed::turnOn() {
  if (mode_ != Mode::ON) {
    mode_ = Mode::ON;
    write(true);
  }
}

void StatusLed::turnOff() {
  if (mode_ != Mode::OFF) {
    mode_ = Mode::OFF;
    write(false);
  }
}

void StatusLed::blink(unsigned long halfPeriodMs) {
  halfPeriodMs_ = halfPeriodMs;
  if (mode_ != Mode::BLINK) {
    mode_ = Mode::BLINK;
    lastToggleMs_ = millis();
    write(true);   // start with the LED on, so a short gas event is visible at once
  }
}

void StatusLed::update() {
  if (mode_ == Mode::BLINK && millis() - lastToggleMs_ >= halfPeriodMs_) {   // unsigned subtraction survives the 50-day millis() wrap
    lastToggleMs_ = millis();
    write(!lit_);
  }
}
