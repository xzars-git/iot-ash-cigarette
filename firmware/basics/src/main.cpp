/**
 * Basics: blink an LED and connect to Wi-Fi, so the LED tells you the Wi-Fi state without looking at the screen.
 *
 *     fast blink = still connecting (or the password is wrong)      slow blink = connected
 *
 * What you learn here:
 *   1. GPIO output: pinMode() and digitalWrite() switch a pin between 0 V and 3.3 V.
 *   2. millis(): the time since power-up in milliseconds. The blink compares it with the last toggle time instead of
 *      using delay(). Why: delay() freezes the whole program. While frozen it cannot check the Wi-Fi, read a sensor or
 *      stop a motor. The robot firmware must never freeze, so it blinks (and does everything else) the millis() way.
 *   3. Wi-Fi station mode: the board joins your router like a phone does. WiFi.status() says if it succeeded.
 *   4. Serial: text from the board to the monitor on your PC (115200 baud).
 *
 * LED_PIN 2 is the small on-board LED labelled IO2. To use an LED on a breadboard instead, change the number (14 is
 * free) and wire: pin ─ 220 Ω resistor ─ LED long leg, LED short leg ─ GND. See README.md.
 */
#include <Arduino.h>
#include <WiFi.h>

#include "config.h"   // copy config.example.h to config.h and fill it in

constexpr int LED_PIN = 2;
constexpr unsigned long BLINK_CONNECTING_MS = 150;   // half period: the LED changes state this often
constexpr unsigned long BLINK_CONNECTED_MS = 1000;
constexpr unsigned long HINT_AFTER_MS = 15000;       // still not connected after this long: print what to check

/** Toggles the LED every `halfPeriodMs`. Returns at once, so the loop can do other work between toggles. */
static void blink(unsigned long halfPeriodMs) {
  static unsigned long lastToggle = 0;
  static bool ledOn = false;
  if (millis() - lastToggle >= halfPeriodMs) {   // unsigned subtraction stays correct when millis() wraps after ~50 days
    lastToggle = millis();
    ledOn = !ledOn;
    digitalWrite(LED_PIN, ledOn ? HIGH : LOW);
  }
}

/** Prints once, when the Wi-Fi state changes, so the monitor shows events and not a flood of repeated lines. */
static void reportChange(bool connected) {
  static bool wasConnected = false;
  if (connected == wasConnected) {
    return;
  }
  wasConnected = connected;
  if (connected) {
    // RSSI is the signal strength in dBm: -30 is excellent, -67 is good, -80 is weak, -90 is unusable.
    Serial.printf("Connected to \"%s\": ip %s, signal %d dBm\n", WIFI_SSID, WiFi.localIP().toString().c_str(), WiFi.RSSI());
  } else {
    Serial.println("Wi-Fi lost, trying again...");
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(LED_PIN, OUTPUT);
  WiFi.mode(WIFI_STA);   // station: join a router (the other mode, access point, would make the board a router)
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.printf("Connecting to \"%s\"...\n", WIFI_SSID);
}

void loop() {
  const bool connected = WiFi.status() == WL_CONNECTED;
  blink(connected ? BLINK_CONNECTED_MS : BLINK_CONNECTING_MS);
  reportChange(connected);

  static unsigned long lastHint = 0;
  if (!connected && millis() > HINT_AFTER_MS && millis() - lastHint > HINT_AFTER_MS) {
    lastHint = millis();
    Serial.println("Still not connected. Check the name and password in config.h (capital letters count), and that the "
                   "router is 2.4 GHz: the ESP32-S3 cannot join a 5 GHz-only network.");
  }
}
