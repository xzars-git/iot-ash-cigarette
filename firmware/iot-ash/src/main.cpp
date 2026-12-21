/**
 * MQ-135 gas sensor + Wi-Fi + LED: the LED blinks while the sensor says there is gas (or smoke) in the air.
 *
 * Where it sits
 * -------------
 *     MQ-135 AO ──(10 k + 20 k divider)──▶ GPIO1 ──▶ analogRead ──▶ smoothing ──▶ compare with the clean-air baseline
 *         ├──▶ the LED:  on = warming up,  off = clean air,  fast blink = gas
 *         ├──▶ the serial monitor: one line a second (use it to tune DELTA_ON)
 *         └──▶ a web page on the board (http://<its ip>/) and /gas as JSON, for any phone or PC on the same Wi-Fi
 *
 * What it teaches
 *   1. A sensor is a number, not a yes/no. analogRead() returns 0 to 4095 (12 bits for 0 to about 3.1 V). Gas is "active"
 *      when that number rises well above what it reads in clean air (the baseline), not above a fixed value: the same
 *      sensor reads differently on another day, in another room, or a minute after it is switched on.
 *   2. Noise. The reading jitters, so it is smoothed (a moving average) before it is compared with anything.
 *   3. Hysteresis. It switches ON above DELTA_ON and back OFF only below DELTA_OFF. With a single threshold, a reading that
 *      sits on the line would make the LED flicker.
 *   4. millis() timing instead of delay(), so the web server, the Wi-Fi and the blink all keep running together.
 *   5. Wi-Fi: the board joins the router and serves a page, like a tiny web server.
 *
 * Wiring: README.md. The signal pin must be an ADC1 pin (GPIO1 to 10): ADC2 stops working while Wi-Fi is on.
 */
#include <Arduino.h>
#include <WebServer.h>
#include <WiFi.h>

#include "config.h"   // copy config.example.h to config.h and fill it in

// ---- wiring ----
constexpr int GAS_PIN = 1;   // MQ-135 AO through the divider. In Arduino names this is A0.
constexpr int LED_PIN = 2;   // the small on-board LED labelled IO2
static_assert(GAS_PIN >= 1 && GAS_PIN <= 10, "GAS_PIN must be an ADC1 pin (GPIO1 to 10): ADC2 does not work while Wi-Fi is on");

// ---- tuning ----
constexpr unsigned long SAMPLE_MS = 50;       // one reading every 50 ms
constexpr float SMOOTHING = 0.1f;             // each reading moves the average 10 % of the way: about 0.5 s of memory
constexpr unsigned long WARMUP_MS = 60000;    // the heater needs minutes to settle: the datasheet says far longer, 60 s is for trying
constexpr unsigned long BASELINE_MS = 10000;  // then 10 s of clean air are averaged into the baseline
constexpr int DELTA_ON = 150;                 // counts above the baseline: gas ON. Tune it with the serial monitor.
constexpr int DELTA_OFF = 75;                 // counts above the baseline: gas OFF again (lower than DELTA_ON on purpose)
constexpr unsigned long BLINK_MS = 150;

enum class Phase { WARMING_UP, CALIBRATING, WATCHING };
static const char *PHASE_NAME[] = {"warming up", "calibrating", "watching"};

Phase phase = Phase::WARMING_UP;
float average = 0;          // the smoothed reading, in ADC counts
float baselineSum = 0;
unsigned baselineCount = 0;
float baseline = 0;         // what clean air reads, measured once after the warm-up
bool gasActive = false;
WebServer server(80);
bool serverStarted = false;

/** One reading, smoothed. Also moves the phase on (warm-up, then baseline) and decides gasActive. */
static void sampleGas() {
  static unsigned long lastSample = 0;
  if (millis() - lastSample < SAMPLE_MS) {
    return;
  }
  lastSample = millis();
  const int raw = analogRead(GAS_PIN);
  average = (average == 0) ? raw : average + SMOOTHING * (raw - average);   // the first reading starts the average

  const unsigned long now = millis();
  if (phase == Phase::WARMING_UP && now >= WARMUP_MS) {
    phase = Phase::CALIBRATING;
  }
  if (phase == Phase::CALIBRATING) {
    baselineSum += average;
    baselineCount++;
    if (now >= WARMUP_MS + BASELINE_MS) {
      baseline = baselineSum / baselineCount;
      phase = Phase::WATCHING;
      Serial.printf("Baseline (clean air) = %.0f counts. Watching: gas is ON above %.0f.\n", baseline, baseline + DELTA_ON);
    }
  }
  if (phase == Phase::WATCHING) {
    const float above = average - baseline;
    if (!gasActive && above > DELTA_ON) {
      gasActive = true;
    } else if (gasActive && above < DELTA_OFF) {
      gasActive = false;
    }
  }
}

/** on = warming up or calibrating (do not trust it yet), off = clean air, fast blink = gas. */
static void updateLed() {
  static unsigned long lastToggle = 0;
  static bool ledOn = false;
  if (phase != Phase::WATCHING) {
    digitalWrite(LED_PIN, HIGH);
  } else if (!gasActive) {
    digitalWrite(LED_PIN, LOW);
  } else if (millis() - lastToggle >= BLINK_MS) {
    lastToggle = millis();
    ledOn = !ledOn;
    digitalWrite(LED_PIN, ledOn ? HIGH : LOW);
  }
}

/** One line a second for the monitor: watch these numbers while you breathe on the sensor, to choose DELTA_ON. */
static void printReading() {
  static unsigned long lastPrint = 0;
  if (millis() - lastPrint < 1000) {
    return;
  }
  lastPrint = millis();
  if (phase == Phase::WATCHING) {
    Serial.printf("gas %4.0f  baseline %4.0f  above %+5.0f  %s\n", average, baseline, average - baseline,
                  gasActive ? "GAS" : "clean");
  } else {
    Serial.printf("gas %4.0f  %s (%lu s)\n", average, PHASE_NAME[(int)phase], millis() / 1000);
  }
}

static String statusJson() {
  char json[160];
  snprintf(json, sizeof json, "{\"gas\":%.0f,\"baseline\":%.0f,\"active\":%s,\"phase\":\"%s\"}", average, baseline,
           gasActive ? "true" : "false", PHASE_NAME[(int)phase]);
  return json;
}

// The page asks /gas once a second and shows the answer. R"HTML( ... )HTML" is a raw string: no escaping inside.
static const char PAGE[] = R"HTML(<!doctype html><meta name=viewport content="width=device-width,initial-scale=1">
<title>Gas sensor</title><body style="font:20px system-ui;margin:2em">
<h1 id=state>...</h1><p>gas <b id=gas>-</b> (clean air: <span id=base>-</span>)</p><p id=phase></p>
<script>
async function tick() {
  const d = await (await fetch('/gas')).json();
  state.textContent = d.active ? 'GAS' : 'clean air';
  gas.textContent = d.gas; base.textContent = d.baseline; phase.textContent = d.phase;
}
setInterval(tick, 1000); tick();
</script>)HTML";

/** Prints the address once when the Wi-Fi comes up, and starts the web server then (it needs a network to listen on). */
static void handleWifi() {
  static bool wasConnected = false;
  const bool connected = WiFi.status() == WL_CONNECTED;
  if (connected == wasConnected) {
    return;
  }
  wasConnected = connected;
  if (!connected) {
    Serial.println("Wi-Fi lost, reconnecting...");
    return;
  }
  // RSSI is the signal strength in dBm: -30 is excellent, -67 good, -80 weak, -90 unusable.
  Serial.printf("Wi-Fi connected, signal %d dBm. Open http://%s/ on a phone or PC on the same Wi-Fi.\n", WiFi.RSSI(),
                WiFi.localIP().toString().c_str());
  if (!serverStarted) {
    server.on("/", []() { server.send(200, "text/html", PAGE); });
    server.on("/gas", []() { server.send(200, "application/json", statusJson()); });
    server.begin();
    serverStarted = true;
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(LED_PIN, OUTPUT);
  analogReadResolution(12);
  analogSetPinAttenuation(GAS_PIN, ADC_11db);   // 11 dB: the pin reads up to about 3.1 V (the divider keeps the sensor below that)
  WiFi.mode(WIFI_STA);                          // station: join a router like a phone does
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.printf("Warming up the sensor for %lu s. The LED stays on until it is ready.\n", WARMUP_MS / 1000);
}

void loop() {
  sampleGas();
  updateLed();
  printReading();
  handleWifi();
  if (serverStarted) {
    server.handleClient();
  }
}
