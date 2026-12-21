/**
 * ClipUpload: sends one gas clip to the Ash Sweeper server over HTTP (POST /api/clips, see server/ashserver/clips.py).
 *
 * The call BLOCKS until the server answers (a clip is 1 to 2 MB: a few seconds over Wi-Fi), so the loop, the sensor and the LED
 * pause meanwhile. That is acceptable once per alarm; a background task would remove the pause if it ever matters.
 */
#pragma once

#include <Arduino.h>

class ClipUpload {
 public:
  /** host/port: the server's HTTP address (the web app's address, port 8000). token: the API token, or "" when the server has none.
   * node: this board's id. fps / triggerFrame: from the recorder. gasRaw: the sensor reading at the alarm.
   * → true when the server saved the clip (HTTP 201); otherwise `error` says why. */
  static bool send(const char *host, int port, const char *token, const String &node, int fps, int triggerFrame, int gasRaw,
                   const uint8_t *data, size_t length, String *error);
};
