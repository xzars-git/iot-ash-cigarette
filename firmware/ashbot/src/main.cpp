/**
 * Ash Sweeper robot, first program: join the Wi-Fi, reach the broker, say "I am online", and show each step on the LED.
 *
 * Where it sits
 * -------------
 *     this board ──Wi-Fi──▶ Mosquitto on the PC ──▶ server (mqtt_link.py) ──▶ the web app's Live page
 *
 * The LED (PIN_STATUS_LED) shows how far the connection got, so you can read it without the serial monitor:
 *
 *     fast blink   (0.15 s)  no Wi-Fi yet (still joining, or a wrong name or password)
 *     medium blink (0.5 s)   Wi-Fi works, but the broker is not reachable (Mosquitto off, firewall, wrong address)
 *     slow blink   (1 s)     online: the server knows this robot
 *
 * The program publishes only the contract's `online` message (contracts/asyncapi.yaml): {"online": true, "ip", "fw"} on
 * ashbot/{id}/online, QoS 1, retained. The same topic carries the last will {"online": false}, so the server and the Live
 * page see the robot go away when the power or the Wi-Fi drops. No motor, no sensor and no command yet.
 * The robot id is the board's MAC address, lowercase, without colons: the contract's "MAC-based id".
 *
 * What it teaches: pinMode/digitalWrite (a pin is 0 V or 3.3 V), and millis(). The blink compares millis() with the last
 * toggle time instead of using delay(), because delay() freezes the whole program: it could not retry the Wi-Fi, read a
 * sensor or stop a motor meanwhile. The robot firmware must never freeze, so everything here is written that way.
 */
#include <Arduino.h>
#include <WiFi.h>
#include <MQTT.h>

#include "config.h"   // copy config.example.h to config.h and fill it in
#include "pins.h"

static const char *FIRMWARE = "0.1.0-online";
static const unsigned long BROKER_RETRY_MS = 2000;
static const unsigned long HINT_EVERY_MS = 15000;   // still not online after this long: print what to check

enum class Link { WIFI_DOWN, BROKER_DOWN, ONLINE };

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

static Link linkState() {
  if (WiFi.status() != WL_CONNECTED) {
    return Link::WIFI_DOWN;
  }
  return mqtt.connected() ? Link::ONLINE : Link::BROKER_DOWN;
}

/** Toggles the LED every `halfPeriodMs`. Returns at once, so the loop can do other work between toggles. */
static void blink(unsigned long halfPeriodMs) {
  static unsigned long lastToggle = 0;
  static bool ledOn = false;
  if (millis() - lastToggle >= halfPeriodMs) {   // unsigned subtraction stays correct when millis() wraps after ~50 days
    lastToggle = millis();
    ledOn = !ledOn;
    digitalWrite(PIN_STATUS_LED, ledOn ? HIGH : LOW);
  }
}

static unsigned long blinkMs(Link link) {
  switch (link) {
    case Link::WIFI_DOWN: return 150;
    case Link::BROKER_DOWN: return 500;
    default: return 1000;
  }
}

/** One try to reach the broker, at most every BROKER_RETRY_MS. The last will is set before connecting: the broker sends
 * it for us when we vanish. A failed try takes about a second inside connect(), which is why it is not done every loop. */
static void tryBroker() {
  static unsigned long lastTry = 0;
  if (lastTry != 0 && millis() - lastTry < BROKER_RETRY_MS) {
    return;
  }
  lastTry = millis();
  mqtt.setWill(onlineTopic.c_str(), "{\"online\":false}", true, 1);   // retained, QoS 1
  if (mqtt.connect(robotId.c_str())) {
    String hello = String("{\"online\":true,\"ip\":\"") + WiFi.localIP().toString() + "\",\"fw\":\"" + FIRMWARE + "\"}";
    mqtt.publish(onlineTopic, hello, true, 1);
  }
}

/** Prints once when the state changes, so the monitor shows events and not a flood of repeated lines. */
static void reportChange(Link link) {
  static Link last = Link::ONLINE;
  static bool first = true;
  if (!first && link == last) {
    return;
  }
  first = false;
  last = link;
  switch (link) {
    case Link::WIFI_DOWN:
      Serial.printf("Wi-Fi: not connected to \"%s\" (yet)\n", WIFI_SSID);
      break;
    case Link::BROKER_DOWN:
      // RSSI is the signal strength in dBm: -30 is excellent, -67 good, -80 weak, -90 unusable.
      Serial.printf("Wi-Fi: connected, ip %s, signal %d dBm. Broker %s:%d not reachable yet\n",
                    WiFi.localIP().toString().c_str(), WiFi.RSSI(), MQTT_HOST, MQTT_PORT);
      break;
    case Link::ONLINE:
      Serial.printf("Online as %s\n", robotId.c_str());
      break;
  }
}

/** While not online, every HINT_EVERY_MS: what to check for the state we are stuck in. */
static void hintWhenStuck(Link link) {
  static unsigned long lastHint = 0;
  if (link == Link::ONLINE || millis() < HINT_EVERY_MS || millis() - lastHint < HINT_EVERY_MS) {
    return;
  }
  lastHint = millis();
  if (link == Link::WIFI_DOWN) {
    Serial.println("Hint: check the name and password in config.h (capital letters count), and that the router is "
                   "2.4 GHz: the ESP32-S3 cannot join a 5 GHz-only network.");
  } else {
    Serial.println("Hint: is Mosquitto running and listening on the network (not only localhost)? Is MQTT_HOST the PC's "
                   "address from ipconfig? Does the Windows firewall allow port 1883 on private networks?");
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_STATUS_LED, OUTPUT);
  WiFi.mode(WIFI_STA);   // station: join a router like a phone does (the other mode would make the board a router)
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  robotId = macId();
  onlineTopic = "ashbot/" + robotId + "/online";
  mqtt.begin(MQTT_HOST, MQTT_PORT, network);
  Serial.printf("Ash Sweeper firmware %s, robot id %s\n", FIRMWARE, robotId.c_str());
}

void loop() {
  mqtt.loop();   // reads incoming messages and keeps the connection alive; does nothing while offline
  const Link link = linkState();
  blink(blinkMs(link));
  reportChange(link);
  hintWhenStuck(link);
  if (link == Link::BROKER_DOWN) {
    tryBroker();
  }
}
