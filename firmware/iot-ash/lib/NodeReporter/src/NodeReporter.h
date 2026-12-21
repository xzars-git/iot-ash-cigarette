/**
 * NodeReporter: decides WHEN the board tells the server what: a CHANGE is sent at once, and in between only a routine reading and status
 * every `quietMs` (30 s), which keeps the traffic small and the page still real-time.
 *
 *     the gas alarm goes on or off  ──▶ at once: a reading and a status (with the alarm flag); on, also an alarm message (an alert)
 *     a part stops or starts working ──▶ at once: a reading and a status; stopping also an alarm message (an alert)
 *     the Wi-Fi comes back          ──▶ an alarm message "the Wi-Fi was down for N s" (it could not be told while it was down)
 *     the server link was down      ──▶ an alarm message "the link to the server was down for N s" once it is back
 *     the link to the server is up  ──▶ a first reading and status right away, so the web page is never empty
 *     during a gas alarm            ──▶ a reading every `alarmMs` (5 s), so the graph follows the event
 *     otherwise                     ──▶ one reading and one status every `quietMs` (30 s)
 *
 * An alarm that cannot be sent because the link is down is kept and sent as soon as it is up. The server stamps each message with the
 * time it arrives, so the board needs no clock. Call update() in every loop() with the current facts: it returns at once.
 */
#pragma once

#include <ServerLink.h>

/** What the board knows right now. */
struct NodeFacts {
  int gasReading;   // ADC counts, smoothed
  int gasAdc;       // the newest single ADC reading
  int gasBaseline;  // clean-air counts, -1 until measured
  float gasPpm;     // estimated ppm, -1 unknown
  const char *gasFault;   // why the gas sensor is not working ("" = it works)
  bool gasAlarm;    // the gas sensor is over its limit
  bool gasOk;       // the gas sensor gives a believable reading
  bool cameraOk;    // the camera delivers pictures
  bool wifiOk;      // the Wi-Fi is connected
  bool serverOk;    // the link to the server (MQTT) is up
  int wifiDbm;      // the Wi-Fi signal strength
};

class NodeReporter {
 public:
  NodeReporter(ServerLink &link, unsigned long quietMs, unsigned long alarmMs) : link_(link), quietMs_(quietMs), alarmMs_(alarmMs) {}

  void update(const NodeFacts &facts);

 private:
  enum Pending { GAS = 1, CAMERA = 2, SENSOR = 4, WIFI = 8, SERVER = 16 };   // alarms waiting to be sent (a bit each)

  void noticeChanges(const NodeFacts &facts);
  void sendPending(const NodeFacts &facts);
  void sendRegular(const NodeFacts &facts);

  ServerLink &link_;
  unsigned long quietMs_;
  unsigned long alarmMs_;
  int pending_ = 0;
  int gasReadingAtAlarm_ = 0;
  int gasReadingAtFault_ = 0;   // the reading when the sensor was judged broken: it shows WHY
  unsigned long wifiDownSinceMs_ = 0;   // when the Wi-Fi went down (0 = it is up)
  int wifiDownSeconds_ = 0;
  unsigned long serverDownSinceMs_ = 0; // when the server link went down while the Wi-Fi was fine (0 = it is up)
  int serverDownSeconds_ = 0;
  bool gasWasAlarm_ = false;
  bool gasWasOk_ = true;
  bool cameraWasOk_ = true;
  bool wifiWasOk_ = false;              // false at boot: the first connection is not a "was down" event (see noticeChanges)
  bool serverWasOk_ = false;            // likewise
  bool healthDirty_ = true;             // a status must be sent: at start, and whenever a part or the alarm changes
  bool readingDirty_ = true;            // a reading must be sent now: the same moments
  unsigned long lastReadingMs_ = 0;
  unsigned long lastHealthMs_ = 0;
  bool sentFirst_ = false;
};
