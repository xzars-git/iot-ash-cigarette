#include "GasSensor.h"

#include <Arduino.h>

namespace {
constexpr unsigned long SAMPLE_MS = 50;      // one reading every 50 ms
constexpr float SMOOTHING = 0.1f;            // each reading moves the average 10 % of the way: about half a second of memory
constexpr float BASELINE_FOLLOW = 0.0002f;   // per reading, while there is no gas: a time constant of about 4 minutes
// For ppm(). Here AO goes straight to the pin (a divider would make it x 2/3), and the ADC full scale (4095) is about 3.1 V (11 dB). The sensor
// is powered from 5 V. The load resistor cancels out when the reading is compared with clean air, so it is not needed here.
constexpr float ADC_FULL_SCALE_V = 3.1f;
constexpr float DIVIDER_GAIN = 1.0f;   // AO volts = pin volts x this. 1.0 = AO wired straight to the pin (no divider); 1.5 with the 10 k + 20 k divider
constexpr float SUPPLY_V = 5.0f;
constexpr float CLEAN_AIR_PPM = 400.0f;   // what clean air counts as on the CO2 curve
constexpr float CURVE_EXPONENT = -2.769f;   // ppm = a * (Rs / R0) ^ -2.769, the usual MQ-135 CO2 fit from the datasheet graph
}  // namespace

GasSensor::GasSensor(int pin, int riseOn, int riseOff, unsigned long warmUpMs, unsigned long baselineMs, int validMin, int validMax,
                     unsigned long faultHoldMs)
    : pin_(pin), riseOn_(riseOn), riseOff_(riseOff), warmUpMs_(warmUpMs), baselineMs_(baselineMs), validMin_(validMin),
      validMax_(validMax), faultHoldMs_(faultHoldMs) {}

void GasSensor::begin() {
  analogReadResolution(12);                  // readings from 0 to 4095
  analogSetPinAttenuation(pin_, ADC_11db);   // 11 dB: the pin reads up to about 3.1 V
}

/** Counts on the pin to the volts at the sensor's AO. */
static float aoVolts(float counts) {
  return counts / 4095.0f * ADC_FULL_SCALE_V * DIVIDER_GAIN;
}

float GasSensor::ppm() const {
  const float v = aoVolts(average_);
  const float v0 = aoVolts(baseline_);
  if (!calibrated_ || v <= 0.01f || v0 <= 0.01f || v >= SUPPLY_V || v0 >= SUPPLY_V) {
    return -1;   // no baseline yet, or a voltage the formula cannot use (0 V is an unplugged sensor)
  }
  const float rsOverClean = ((SUPPLY_V - v) / v) / ((SUPPLY_V - v0) / v0);   // Rs of now divided by Rs of clean air
  return CLEAN_AIR_PPM * powf(rsOverClean, CURVE_EXPONENT);
}

const char *GasSensor::faultReason() const {
  if (working_) {
    return "";
  }
  return average_ < validMin_ ? "below_min" : "above_max";
}

bool GasSensor::isWarmedUp() const {
  return millis() >= warmUpMs_;
}

/** The "is the sensor working" answer, with a hold time in both directions so noise at the edge of the range cannot flap it. */
void GasSensor::trackValidity(unsigned long now) {
  const bool valid = average_ >= validMin_ && average_ <= validMax_;
  if (valid == working_) {
    changeSinceMs_ = 0;   // the reading agrees with the answer: nothing is pending
  } else if (changeSinceMs_ == 0) {
    changeSinceMs_ = now;
  } else if (now - changeSinceMs_ >= faultHoldMs_) {
    working_ = valid;
    changeSinceMs_ = 0;
  }
}

/** Measures the clean-air baseline after the warm-up, then decides "gas" from the rise above it. */
void GasSensor::trackGas(unsigned long now) {
  if (!working_ || now < warmUpMs_) {
    detected_ = false;   // a broken sensor and a cold heater say nothing about gas
    return;
  }
  if (!calibrated_) {
    baselineSum_ += average_;
    baselineCount_++;
    if (now >= warmUpMs_ + baselineMs_) {
      baseline_ = baselineSum_ / baselineCount_;
      calibrated_ = true;
    }
    return;
  }
  const float rise = average_ - baseline_;
  if (!detected_ && rise > riseOn_) {
    detected_ = true;
  } else if (detected_ && rise < riseOff_) {
    detected_ = false;
  }
  if (!detected_) {
    baseline_ += (average_ - baseline_) * BASELINE_FOLLOW;   // slow drift is not gas
  }
}

void GasSensor::update() {
  if (millis() - lastSampleMs_ < SAMPLE_MS) {
    return;   // not time yet: other code runs meanwhile. This is millis() timing, instead of a blocking delay().
  }
  lastSampleMs_ = millis();

  const int raw = analogRead(pin_);
  rawSample_ = raw;
  average_ = firstReading_ ? raw : average_ + SMOOTHING * (raw - average_);   // the first reading starts the average
  firstReading_ = false;

  trackValidity(lastSampleMs_);
  trackGas(lastSampleMs_);
}
