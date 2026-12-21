/**
 * The story of the program, in one screen: read the gas sensor, join the Wi-Fi, and blink the LED while there is gas.
 *
 *     blue = the sensor is warming up      off = clean air      pink, blinking = gas detected
 *
 * Each part lives in its own file, so this one only says WHAT happens:
 *     lib/GasSensor        how the sensor is read and when it says "gas"
 *     lib/StatusLed        how the LED is switched and blinked
 *     lib/WifiConnection   how the Wi-Fi is joined
 *     include/pins.h       which wire goes to which pin      include/settings.h   the numbers you tune
 *     include/config.h     your Wi-Fi name and password (copy config.example.h; git ignores it)
 */
#include <Arduino.h>
#include <GasSensor.h>
#include <StatusLed.h>
#include <WifiConnection.h>

#include "config.h"
#include "pins.h"
#include "settings.h"

GasSensor gas(GAS_PIN, GAS_ON_ABOVE, GAS_OFF_BELOW, WARM_UP_MS);
StatusLed led(LED_PIN);
WifiConnection wifi;

/** One line a second on the serial monitor: watch the number while you bring smoke near the sensor, then tune settings.h. */
static void printReadingEachSecond() {
  static unsigned long lastPrint = 0;
  if (millis() - lastPrint < 1000) {
    return;
  }
  lastPrint = millis();
  const char *state = !gas.isWarmedUp() ? "warming up" : gas.isGasDetected() ? "GAS" : "clean";
  Serial.printf("gas %4d  %s\n", gas.reading(), state);
}

void setup() {
  Serial.begin(115200);
  gas.begin();
  led.begin();
  wifi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.printf("Warming up the sensor for %lu s. The LED stays blue until it is ready.\n", WARM_UP_MS / 1000);
}

void loop() {
  gas.update();
  wifi.update();

  if (!gas.isWarmedUp()) {
    led.turnOn(COLOR_WARMING_UP);
  } else if (gas.isGasDetected()) {
    led.blink(COLOR_GAS, BLINK_MS);
  } else {
    led.turnOff();
  }
  led.update();

  printReadingEachSecond();
}
