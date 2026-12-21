/**
 * The story of the program, in one screen: read the gas sensor, join the Wi-Fi, send the readings to the server, blink the LED
 * while there is gas, and when the gas alarm goes off, send a 5 second video of what the camera saw around it.
 *
 *     blue = the sensor is warming up      off = clean air      red, blinking = gas detected
 *
 * Each part lives in its own file, so this one only says WHAT happens:
 *     lib/GasSensor        how the sensor is read and when it says "gas"
 *     lib/StatusLed        how the LED is switched and blinked
 *     lib/WifiConnection   how the Wi-Fi is joined
 *     lib/ServerLink       how readings reach the server on your PC (MQTT)
 *     lib/CameraSource     how pictures are taken
 *     lib/ClipRecorder     the last few seconds of pictures, kept so the lead-up to an alarm can be saved
 *     lib/ClipUpload       how a clip reaches the server (HTTP)
 *     include/pins.h       which wire goes to which pin      include/settings.h   the numbers you tune
 *     include/config.h     your Wi-Fi, the server's address and token (copy config.example.h; git ignores it)
 */
#include <Arduino.h>
#include <CameraSource.h>
#include <ClipRecorder.h>
#include <ClipUpload.h>
#include <GasSensor.h>
#include <ServerLink.h>
#include <StatusLed.h>
#include <WifiConnection.h>

#include "config.h"
#include "pins.h"
#include "settings.h"

static const char *FIRMWARE_VERSION = "0.3.0-gas-video";

GasSensor gas(GAS_PIN, GAS_ON_ABOVE, GAS_OFF_BELOW, WARM_UP_MS);
StatusLed led(LED_PIN);
WifiConnection wifi;
ServerLink serverLink(MQTT_HOST, MQTT_PORT, FIRMWARE_VERSION);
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
  const char *state = !gas.isWarmedUp() ? "warming up" : gas.isGasDetected() ? "GAS" : "clean";
  Serial.printf("gas %4d  %s\n", gas.reading(), state);
}

/** A one-time colour test at power-up: red, green, blue, then the gas colour, half a second each. It proves the LED pin works and
 * shows if the colours come out right (if "red" looks green, the LED uses another colour order). delay() is fine here:
 * it runs once, before loop() starts, so nothing else is waiting. */
static void colourTest() {
  Serial.println("LED test: red, green, blue, then the gas colour");
  const Rgb colours[] = {{60, 0, 0}, {0, 60, 0}, {0, 0, 60}, COLOR_GAS};
  for (const Rgb &colour : colours) {
    led.turnOn(colour);
    delay(500);
  }
  led.turnOff();
}

/** Sends the smoothed reading to the server once every `intervalMs`. */
static void sendReadingEvery(unsigned long intervalMs) {
  static unsigned long lastSend = 0;
  if (millis() - lastSend < intervalMs) {
    return;
  }
  lastSend = millis();
  serverLink.sendGas(gas.reading());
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
  gas.begin();
  led.begin();
  colourTest();
  wifi.begin(WIFI_SSID, WIFI_PASSWORD);
  serverLink.begin();   // after wifi.begin(): the id comes from the Wi-Fi's MAC address
  if (!camera.begin(JPEG_QUALITY) || !recorder.begin()) {
    Serial.println("Clips are OFF: the gas sensor, the LED and the readings still work.");
  }
  Serial.printf("Warming up the sensor for %lu s. The LED stays blue until it is ready.\n", WARM_UP_MS / 1000);
}

void loop() {
  gas.update();
  wifi.update();
  serverLink.update();
  sendReadingEvery(SEND_MS);
  recorder.update();
  recordGasEvents();

  if (!gas.isWarmedUp()) {
    led.turnOn(COLOR_WARMING_UP);
  } else if (gas.isGasDetected()) {
    led.blink(COLOR_GAS, BLINK_MS);
  } else {
    led.turnOff();
  }
  led.update();

  printReadingEachSecond();
}
