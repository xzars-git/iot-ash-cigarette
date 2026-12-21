#include "GasSensor.h"

#include <Arduino.h>

namespace {
constexpr unsigned long SAMPLE_MS = 50;   // one reading every 50 ms
constexpr float SMOOTHING = 0.1f;         // each reading moves the average 10 % of the way: about half a second of memory
}  // namespace

GasSensor::GasSensor(int pin, int onAbove, int offBelow, unsigned long warmUpMs, int validMin, int validMax)
    : pin_(pin), onAbove_(onAbove), offBelow_(offBelow), warmUpMs_(warmUpMs), validMin_(validMin), validMax_(validMax) {}

void GasSensor::begin() {
  analogReadResolution(12);                  // readings from 0 to 4095
  analogSetPinAttenuation(pin_, ADC_11db);   // 11 dB: the pin reads up to about 3.1 V
}

bool GasSensor::isWarmedUp() const {
  return millis() >= warmUpMs_;
}

void GasSensor::update() {
  if (millis() - lastSampleMs_ < SAMPLE_MS) {
    return;   // not time yet: other code runs meanwhile. This is millis() timing, instead of a blocking delay().
  }
  lastSampleMs_ = millis();

  const int raw = analogRead(pin_);
  average_ = firstReading_ ? raw : average_ + SMOOTHING * (raw - average_);   // the first reading starts the average
  firstReading_ = false;

  if (!isWarmedUp()) {
    detected_ = false;
  } else if (!detected_ && average_ > onAbove_) {
    detected_ = true;
  } else if (detected_ && average_ < offBelow_) {
    detected_ = false;
  }
}
