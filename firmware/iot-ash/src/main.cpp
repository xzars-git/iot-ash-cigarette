/**
 * The story of the program, in one screen: watch the gas sensor, the camera, the Wi-Fi and the server link; show their state with
 * the LED; tell the server at once about trouble and once an hour when all is quiet; and when the gas alarm goes off, send a
 * 5 second video of what the camera saw around it.
 *
 *     LED, all fine:    white → yellow → blue → purple → ...  one solid colour a second (camera, gas sensor, Wi-Fi, server)
 *     LED, a part is broken:  that part's colour BLINKS fast (white = camera, yellow = gas sensor, blue = Wi-Fi, purple = server)
 *     LED, gas alarm:   red, blinking fast
 *     LED, warming up: orange, blinking slowly, for the first 70 s (heating, then measuring clean air)
 *
 * Each part lives in its own file, so this one only says WHAT happens:
 *     lib/GasSensor        how the sensor is read and when it says "gas"
 *     lib/StatusLed        how the LED is switched and blinked          lib/StatusDisplay   what the LED shows for the board's state
 *     lib/WifiConnection   how the Wi-Fi is joined                     lib/ServerLink      how messages reach the server (MQTT)
 *     lib/NodeReporter     when to tell the server what (alarms at once, a status every hour)
 *     lib/CameraSource     how pictures are taken                       lib/ClipRecorder    the last seconds of pictures, for the replay
 *     lib/ClipUpload       how a clip reaches the server (HTTP)
 *     include/pins.h       which wire goes to which pin      include/settings.h   the numbers and colours you tune
 *     include/config.h     your Wi-Fi, the server's address and token (copy config.example.h; git ignores it)
 */
#include <Arduino.h>
#include <CameraSource.h>
#include <ClipRecorder.h>
#include <ClipUpload.h>
#include <GasSensor.h>
#include <NodeReporter.h>
#include <ServerLink.h>
#include <StatusDisplay.h>
#include <StatusLed.h>
#include <WifiConnection.h>

#include "config.h"
#include "pins.h"
#include "settings.h"

static const char *FIRMWARE_VERSION = "0.4.0-status";

GasSensor gas(GAS_PIN, GAS_RISE_ON, GAS_RISE_OFF, WARM_UP_MS, GAS_BASELINE_MS, GAS_VALID_MIN, GAS_VALID_MAX, GAS_FAULT_HOLD_MS);
StatusLed led(LED_PIN);
StatusDisplay display(led, STATUS_SLOT_MS, FAULT_BLINK_MS, ALARM_BLINK_MS, COLOR_ALARM, COLOR_WARMING, WARM_BLINK_MS);
WifiConnection wifi;
ServerLink serverLink(MQTT_HOST, MQTT_PORT, FIRMWARE_VERSION);
NodeReporter reporter(serverLink, REPORT_QUIET_MS, REPORT_ALARM_MS);
CameraSource camera(CAMERA_PINS);
ClipRecorder recorder(camera, CLIP_FPS, CLIP_BEFORE_S * CLIP_FPS, CLIP_AFTER_S * CLIP_FPS, CLIP_SLOT_BYTES);

int gasAtAlarm = 0;   // the sensor reading when the alarm went off, sent with the clip

/** One line a second on the serial monitor: watch the number while you bring smoke near the sensor, then tune settings.h. */
static void printReadingEachSecond() {
  static unsigned long lastPrint = 0;
  if (millis() - lastPrint < 1000) {
    return;
  }
  lastPrint = millis();
  const char *state = !gas.isWarmedUp() ? "warming up" : !gas.isCalibrated() ? "measuring clean air" : gas.isGasDetected() ? "GAS" : "clean";
  Serial.printf("gas %4d raw %4d (clean air %4d, rise %+4d, ~%.0f ppm est.)  %-19s camera %-5s sensor %-5s wifi %-5s server %s%s%s\n",
                gas.reading(), gas.rawSample(), gas.baseline(), gas.isCalibrated() ? gas.reading() - gas.baseline() : 0,
                gas.ppm() < 0 ? 0.0f : gas.ppm(), state, recorder.isHealthy() ? "ok" : "DOWN", gas.isWorking() ? "ok" : "DOWN",
                wifi.isConnected() ? "ok" : "DOWN", serverLink.isConnected() ? "ok" : "DOWN", gas.isWorking() ? "" : "  <- sensor: ",
                gas.faultReason());
}

/** A one-time colour test at power-up: every colour of the cycle, then the alarm colour, half a second each. It proves the LED pin
 * works and shows if the colours come out right (if "white" looks green, the LED uses another colour order). delay() is fine here:
 * it runs once, before loop() starts, so nothing else is waiting. */
static void colourTest() {
  Serial.println("LED test: white (camera), yellow (gas sensor), blue (Wi-Fi), purple (server), red (alarm)");
  const Rgb colours[] = {COLOR_CAMERA, COLOR_GAS_SENSOR, COLOR_WIFI, COLOR_SERVER, COLOR_ALARM};
  for (const Rgb &colour : colours) {
    led.turnOn(colour);
    delay(500);
  }
  led.turnOff();
}

/** Sends the finished clip to the server (this blocks for a few seconds), then lets the recorder start again. */
static void sendClip() {
  size_t length = 0;
  const uint8_t *bytes = recorder.clipBytes(&length);
  String error;
  Serial.printf("Clip: sending %d pictures, %u bytes...\n", recorder.frameCount(), static_cast<unsigned>(length));
  if (!wifi.isConnected()) {
    Serial.println("Clip: dropped, no Wi-Fi.");
  } else if (ClipUpload::send(MQTT_HOST, SERVER_PORT, API_TOKEN, serverLink.id(), recorder.fps(), recorder.triggerFrame(),
                              gasAtAlarm, bytes, length, &error)) {
    Serial.println("Clip: saved on the server. Watch it on the Records page.");
  } else {
    Serial.printf("Clip: not sent (%s). Is the server running and listening on the network (ASH_HTTP_HOST=0.0.0.0)?\n", error.c_str());
  }
  recorder.releaseClip();
}

/** When the gas alarm goes off (the moment gas turns from "no" to "yes"), starts a clip; when the clip is finished, sends it. */
static void recordGasEvents() {
  static bool gasBefore = false;
  static unsigned long lastClipMs = 0;
  const bool gasNow = gas.isGasDetected();
  const bool cooledDown = lastClipMs == 0 || millis() - lastClipMs >= CLIP_COOLDOWN_MS;
  if (gasNow && !gasBefore && cooledDown) {
    gasAtAlarm = gas.reading();
    lastClipMs = millis();
    recorder.trigger();
    Serial.printf("Gas alarm (reading %d): recording %d s after the alarm, with %d s before it.\n", gasAtAlarm, CLIP_AFTER_S, CLIP_BEFORE_S);
  }
  gasBefore = gasNow;
  if (recorder.isClipReady()) {
    sendClip();
  }
}

void setup() {
  Serial.begin(115200);
  setCpuFrequencyMhz(CPU_MHZ);   // cooler than the 240 MHz default; call before the Wi-Fi starts
  gas.begin();
  led.begin();
  colourTest();
  wifi.begin(WIFI_SSID, WIFI_PASSWORD);
  serverLink.begin();   // after wifi.begin(): the id comes from the Wi-Fi's MAC address
  if (!camera.begin(JPEG_QUALITY, CAMERA_XCLK_MHZ) || !recorder.begin()) {
    Serial.println("Clips are OFF (and the camera counts as broken: the LED blinks white). The rest still works.");
  }
  Serial.printf("Warming up the sensor for %lu s.\n", WARM_UP_MS / 1000);
}

void loop() {
  gas.update();
  wifi.update();
  serverLink.update();
  recorder.update();
  recordGasEvents();

  const bool cameraOk = recorder.isHealthy();
  const bool sensorOk = gas.isWorking();
  const bool wifiOk = wifi.isConnected();
  const bool serverOk = serverLink.isConnected();
  reporter.update({gas.reading(), gas.rawSample(), gas.isCalibrated() ? gas.baseline() : -1, gas.ppm(), gas.faultReason(), gas.isGasDetected(), sensorOk, cameraOk, wifiOk, serverOk, WiFi.RSSI()});
  const PartStatus parts[] = {{COLOR_CAMERA, cameraOk}, {COLOR_GAS_SENSOR, sensorOk}, {COLOR_WIFI, wifiOk}, {COLOR_SERVER, serverOk}};
  display.update(parts, 4, gas.isGasDetected(), !gas.isCalibrated());

  printReadingEachSecond();
}
