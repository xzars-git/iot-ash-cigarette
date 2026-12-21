#include "ServerLink.h"

namespace {
constexpr unsigned long RETRY_MS = 2000;       // try to reach the broker at most this often
constexpr unsigned long HINT_EVERY_MS = 15000; // while it stays unreachable, remind what to check this often
}  // namespace

ServerLink::ServerLink(const char *host, int port, const char *firmware)
    : host_(host), port_(port), firmware_(firmware), client_(256) {}

void ServerLink::begin() {
  String mac = WiFi.macAddress();   // only valid after WiFi.mode(): before that it reads as zeros
  mac.replace(":", "");
  mac.toLowerCase();               // the contract's id: lowercase, no colons
  id_ = mac;
  onlineTopic_ = "ashbot/" + id_ + "/online";
  telemetryTopic_ = "ashbot/" + id_ + "/telemetry";
  alarmTopic_ = "ashbot/" + id_ + "/alarm";
  healthTopic_ = "ashbot/" + id_ + "/health";
  net_.setTimeout(1);              // seconds: an unreachable broker must not freeze the program for long
  client_.setKeepAlive(60);        // seconds. The default is 10: sending a clip blocks the loop for a few seconds, the broker then thought the
                                   // board had vanished and published its last will ("offline") after every replay
  client_.begin(host_, port_, net_);
}

void ServerLink::tryConnect() {
  client_.setWill(onlineTopic_.c_str(), "{\"online\":false}", true, 1);   // retained, QoS 1: sent by the broker if we vanish
  if (client_.connect(id_.c_str())) {
    const String hello = "{\"online\":true,\"ip\":\"" + WiFi.localIP().toString() + "\",\"fw\":\"" + firmware_ + "\"}";
    client_.publish(onlineTopic_, hello, true, 1);
    return;
  }
  if (millis() - lastHintMs_ >= HINT_EVERY_MS) {
    lastHintMs_ = millis();
    Serial.printf("Server: cannot reach %s:%d. Is Mosquitto running on the PC and listening on the network (not only "
                  "localhost)? Is the address the PC's address from ipconfig? Does the firewall allow port 1883?\n",
                  host_, port_);
  }
}

void ServerLink::update() {
  client_.loop();   // reads incoming data and keeps the connection alive; does nothing while offline
  const bool connected = client_.connected();
  if (connected != wasConnected_) {
    wasConnected_ = connected;
    if (connected) {
      Serial.printf("Server: connected to %s:%d as %s\n", host_, port_, id_.c_str());
    } else {
      Serial.println("Server: connection lost, trying again...");
    }
  }
  if (connected || WiFi.status() != WL_CONNECTED) {
    return;   // nothing to do, or no Wi-Fi to try on
  }
  if (lastTryMs_ != 0 && millis() - lastTryMs_ < RETRY_MS) {
    return;
  }
  lastTryMs_ = millis();
  tryConnect();
}

void ServerLink::sendGas(int gasRaw, int gasAdc, int baseline, float ppm) {
  if (!client_.connected()) {
    return;
  }
  String json = "{\"gas_raw\":" + String(gasRaw) + ",\"gas_adc\":" + String(gasAdc);
  if (baseline >= 0) {
    json += ",\"gas_base\":" + String(baseline);
  }
  if (ppm >= 0) {
    json += ",\"gas_ppm\":" + String(ppm, 1);
  }
  client_.publish(telemetryTopic_, json + "}", false, 0);
}

bool ServerLink::sendAlarm(const char *kind, int reading, int seconds) {
  if (!client_.connected()) {
    return false;
  }
  String json = String("{\"kind\":\"") + kind + "\"";
  if (reading >= 0) {
    json += ",\"reading\":" + String(reading);
  }
  if (seconds >= 0) {
    json += ",\"seconds\":" + String(seconds);
  }
  return client_.publish(alarmTopic_, json + "}", false, 1);   // QoS 1: the broker confirms it arrived
}

bool ServerLink::sendHealth(unsigned long uptimeS, bool gasOk, bool cameraOk, bool gasAlarm, int wifiDbm, const char *gasFault) {
  if (!client_.connected()) {
    return false;
  }
  const String json = "{\"uptime_s\":" + String(uptimeS) + ",\"gas_ok\":" + (gasOk ? "true" : "false") +
                      ",\"camera_ok\":" + (cameraOk ? "true" : "false") + ",\"gas_alarm\":" + (gasAlarm ? "true" : "false") + ",\"wifi_dbm\":" + String(wifiDbm) +
                      (gasFault[0] != '\0' ? String(",\"gas_fault\":\"") + gasFault + "\"" : String("")) + "}";
  return client_.publish(healthTopic_, json, false, 1);
}
