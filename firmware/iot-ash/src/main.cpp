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

/** A one-time colour test at power-up: red, green, blue, then the gas pink, half a second each. It proves the LED pin works and
 * shows if the colours come out right (if "red" looks green, the LED uses another colour order). delay() is fine here:
 * it runs once, before loop() starts, so nothing else is waiting. */
static void colourTest() {
  Serial.println("LED test: red, green, blue, pink");
  const Rgb colours[] = {{60, 0, 0}, {0, 60, 0}, {0, 0, 60}, COLOR_GAS};
  for (const Rgb &colour : colours) {
    led.turnOn(colour);
    delay(500);
  }
  led.turnOff();
}

void setup() {
  Serial.begin(115200);
  gas.begin();
  led.begin();
  colourTest();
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
