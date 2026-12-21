/**
 * ServerLink: sends this board's readings to the Ash Sweeper server on your PC, over MQTT.
 *
 *     this board ──Wi-Fi──▶ Mosquitto (the MQTT broker on the PC, port 1883) ──▶ the server ──▶ database + the web app
 *
 * It speaks the project's message contract (contracts/asyncapi.yaml). Topics are ashbot/<id>/online and ashbot/<id>/telemetry,
 * where <id> is this board's MAC address in lowercase without colons. Messages:
 *   online     {"online":true,"ip":"...","fw":"..."} (retained, QoS 1) when connected, and the broker sends the "last will"
 *              {"online":false} for us when the board vanishes, so the web app sees it go away.
 *   telemetry  {"gas_raw":412} (QoS 0) for each reading.
 *
 * Nothing here waits for long: update() retries a lost connection at most every 2 s. One try that cannot reach the broker
 * blocks for up to about a second inside the MQTT library, so an unreachable broker makes the LED blink stutter a little.
 */
#pragma once

#include <Arduino.h>
#include <MQTT.h>
#include <WiFi.h>

class ServerLink {
 public:
  /** host: the PC's address on your Wi-Fi (ipconfig), not "localhost". firmware: a version text sent with "online". */
  ServerLink(const char *host, int port, const char *firmware);

  /** Call once in setup(), after the Wi-Fi has been started (the id is read from the board's MAC address). */
  void begin();

  /** Call every loop(): keeps the connection alive and reconnects when it drops. Prints one line when the state changes. */
  void update();

  bool isConnected() { return client_.connected(); }

  /** Sends one gas reading (ADC counts) as telemetry. Does nothing while not connected. */
  void sendGas(int gasRaw);

  /** This board's id as the server sees it, for example "a1b2c3d4e5f6". */
  const String &id() const { return id_; }

 private:
  void tryConnect();

  const char *host_;
  int port_;
  const char *firmware_;
  WiFiClient net_;
  MQTTClient client_;
  String id_;
  String onlineTopic_;
  String telemetryTopic_;
  unsigned long lastTryMs_ = 0;
  unsigned long lastHintMs_ = 0;
  bool wasConnected_ = false;
};
