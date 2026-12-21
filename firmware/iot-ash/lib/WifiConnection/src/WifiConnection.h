/**
 * WifiConnection: joins your Wi-Fi like a phone does (station mode) and prints what happens on the serial monitor.
 *
 * The ESP32 keeps retrying by itself if the Wi-Fi drops, so this class only starts the connection and reports changes.
 * Call update() in every loop(): it prints one line when the state changes, not a flood of repeated lines.
 */
#pragma once

class WifiConnection {
 public:
  /** Call once in setup(): starts joining the network. Returns at once; the connection comes a moment later. */
  void begin(const char *ssid, const char *password);

  /** Call every loop(): prints "connected" (with the IP and the signal strength) or "lost" when the state changes. */
  void update();

  bool isConnected() const;

 private:
  bool wasConnected_ = false;
};
