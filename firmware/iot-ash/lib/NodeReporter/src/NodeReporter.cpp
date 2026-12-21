#include "NodeReporter.h"

#include <Arduino.h>

namespace {
constexpr unsigned long MIN_WIFI_OUTAGE_S = 5;   // a shorter Wi-Fi or server blip is not worth an alert
}

/** Looks at what changed since the last loop, and notes the alarms to send and whether the status changed. */
void NodeReporter::noticeChanges(const NodeFacts &facts) {
  if (facts.gasAlarm && !gasWasAlarm_) {
    pending_ |= GAS;
    gasReadingAtAlarm_ = facts.gasReading;
  }
  if (!facts.gasOk && gasWasOk_) {
    pending_ |= SENSOR;
    gasReadingAtFault_ = facts.gasReading;
  }
  if (!facts.cameraOk && cameraWasOk_) {
    pending_ |= CAMERA;
  }
  if (facts.gasOk != gasWasOk_ || facts.cameraOk != cameraWasOk_ || facts.gasAlarm != gasWasAlarm_) {
    healthDirty_ = true;   // a change goes out at once, not at the next routine report
    readingDirty_ = true;
  }
  // the Wi-Fi: remember when it went down, and tell the server how long once it is back (the first connection after boot is no outage)
  if (!facts.wifiOk && wifiWasOk_ && wifiDownSinceMs_ == 0) {
    wifiDownSinceMs_ = millis();
  }
  if (facts.wifiOk && wifiDownSinceMs_ != 0) {
    const unsigned long seconds = (millis() - wifiDownSinceMs_) / 1000;
    wifiDownSinceMs_ = 0;
    if (seconds >= MIN_WIFI_OUTAGE_S) {
      pending_ |= WIFI;
      wifiDownSeconds_ = static_cast<int>(seconds);
    }
  }
  // the server link: told once it is back, with its length. Only an outage with a working Wi-Fi counts: a Wi-Fi outage reports itself above.
  if (!facts.wifiOk) {
    serverDownSinceMs_ = 0;
  } else if (!facts.serverOk && serverWasOk_ && serverDownSinceMs_ == 0) {
    serverDownSinceMs_ = millis();
  }
  if (facts.serverOk && serverDownSinceMs_ != 0) {
    const unsigned long seconds = (millis() - serverDownSinceMs_) / 1000;
    serverDownSinceMs_ = 0;
    if (seconds >= MIN_WIFI_OUTAGE_S) {
      pending_ |= SERVER;
      serverDownSeconds_ = static_cast<int>(seconds);
    }
  }
  serverWasOk_ = facts.serverOk;
  gasWasAlarm_ = facts.gasAlarm;
  gasWasOk_ = facts.gasOk;
  cameraWasOk_ = facts.cameraOk;
  wifiWasOk_ = facts.wifiOk;
}

/** Sends each waiting alarm once the link is up; one that fails stays waiting. */
void NodeReporter::sendPending(const NodeFacts &facts) {
  if ((pending_ & GAS) && link_.sendAlarm("gas", gasReadingAtAlarm_, -1)) {
    pending_ &= ~GAS;
  }
  if ((pending_ & SENSOR) && link_.sendAlarm("sensor_fault", gasReadingAtFault_, -1)) {
    pending_ &= ~SENSOR;
  }
  if ((pending_ & CAMERA) && link_.sendAlarm("camera_fault", -1, -1)) {
    pending_ &= ~CAMERA;
  }
  if ((pending_ & WIFI) && link_.sendAlarm("wifi_fault", -1, wifiDownSeconds_)) {
    pending_ &= ~WIFI;
  }
  if ((pending_ & SERVER) && link_.sendAlarm("server_fault", -1, serverDownSeconds_)) {
    pending_ &= ~SERVER;
  }
}

/** The reading and the status: often while something is wrong, once per quiet period otherwise. */
void NodeReporter::sendRegular(const NodeFacts &facts) {
  const unsigned long every = facts.gasAlarm ? alarmMs_ : quietMs_;
  const unsigned long now = millis();
  if (!sentFirst_ || readingDirty_ || now - lastReadingMs_ >= every) {
    link_.sendGas(facts.gasReading, facts.gasAdc, facts.gasBaseline, facts.gasPpm);
    lastReadingMs_ = now;
    readingDirty_ = false;
  }
  if (healthDirty_ || !sentFirst_ || now - lastHealthMs_ >= quietMs_) {
    if (link_.sendHealth(now / 1000, facts.gasOk, facts.cameraOk, facts.gasAlarm, facts.wifiOk ? facts.wifiDbm : 0, facts.gasFault)) {
      healthDirty_ = false;
      lastHealthMs_ = now;
    }
  }
  sentFirst_ = true;
}

void NodeReporter::update(const NodeFacts &facts) {
  noticeChanges(facts);
  if (!link_.isConnected()) {
    sentFirst_ = false;   // when the link comes back, send a reading and a status at once
    return;
  }
  sendPending(facts);
  sendRegular(facts);
}
