#include "WifiConnection.h"

#include <Arduino.h>
#include <WiFi.h>

void WifiConnection::begin(const char *ssid, const char *password) {
  WiFi.mode(WIFI_STA);   // station: join a router (the other mode, access point, would make the board a router itself)
  WiFi.begin(ssid, password);
  Serial.printf("Wi-Fi: connecting to \"%s\"...\n", ssid);
}

bool WifiConnection::isConnected() const {
  return WiFi.status() == WL_CONNECTED;
}

void WifiConnection::update() {
  const bool connected = isConnected();
  if (connected == wasConnected_) {
    return;
  }
  wasConnected_ = connected;
  if (connected) {
    // RSSI is the signal strength in dBm: -30 is excellent, -67 good, -80 weak, -90 unusable.
    Serial.printf("Wi-Fi: connected, ip %s, signal %d dBm\n", WiFi.localIP().toString().c_str(), WiFi.RSSI());
  } else {
    Serial.println("Wi-Fi: lost, trying again...");
  }
}
