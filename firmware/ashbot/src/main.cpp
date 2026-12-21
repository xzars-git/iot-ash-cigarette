/**
 * Ash Sweeper robot, first program: connect to Wi-Fi and the broker, and say "I am online".
 *
 * Where it sits
 * -------------
 *     this board ──Wi-Fi──▶ Mosquitto on the PC ──▶ server (mqtt_link.py) ──▶ the web app's Live page
 *
 * It publishes only the contract's `online` message (contracts/asyncapi.yaml): {"online": true, "ip", "fw"} on
 * ashbot/{id}/online, QoS 1, retained. The same topic carries the last will {"online": false}, so the server and the
 * Live page see the robot go away when the power or the Wi-Fi drops. No motor, no sensor and no command yet:
 * this proves the whole path from the board to the screen before anything can move.
 *
 * The robot id is the board's MAC address, lowercase, without colons: the contract's "MAC-based id".
 */
#include <Arduino.h>
#include <WiFi.h>
#include <MQTT.h>

#include "config.h"   // copy config.example.h to config.h and fill it in

static const char *FIRMWARE = "0.1.0-online";
static const unsigned long RETRY_MS = 2000;

WiFiClient network;
MQTTClient mqtt(256);
String robotId;
String onlineTopic;

/** The board's MAC as a lowercase id like "a1b2c3d4e5f6". Call it after WiFi.mode(): before that the MAC reads as zeros. */
static String macId() {
  String mac = WiFi.macAddress();
  mac.replace(":", "");
  mac.toLowerCase();
  return mac;
}

/** Blocks until the Wi-Fi is connected: nothing works without it, and a robot that never moved yet cannot hurt anything. */
static void connectWifi() {
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.print("Wi-Fi");
  while (WiFi.status() != WL_CONNECTED) {
    delay(250);
    Serial.print('.');
  }
  Serial.printf(" connected, ip %s\n", WiFi.localIP().toString().c_str());
}

/** Connects with the last will set first (the broker sends it when we vanish), then announces we are online. */
static void connectBroker() {
  mqtt.setWill(onlineTopic.c_str(), "{\"online\":false}", true, 1);   // retained, QoS 1
  Serial.print("MQTT");
  while (!mqtt.connect(robotId.c_str())) {
    delay(RETRY_MS);
    Serial.print('.');
  }
  String hello = String("{\"online\":true,\"ip\":\"") + WiFi.localIP().toString() + "\",\"fw\":\"" + FIRMWARE + "\"}";
  mqtt.publish(onlineTopic, hello, true, 1);
  Serial.printf(" connected as %s\n", robotId.c_str());
}

void setup() {
  Serial.begin(115200);
  delay(500);   // the USB serial port needs a moment before the first line is read by the monitor
  connectWifi();
  robotId = macId();
  onlineTopic = "ashbot/" + robotId + "/online";
  mqtt.begin(MQTT_HOST, MQTT_PORT, network);
  connectBroker();
}

void loop() {
  mqtt.loop();
  if (WiFi.status() != WL_CONNECTED) {
    connectWifi();
  }
  if (!mqtt.connected()) {
    connectBroker();   // a dropped broker link: reconnect and announce again
  }
  delay(10);
}
