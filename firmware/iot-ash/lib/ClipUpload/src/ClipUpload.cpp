#include "ClipUpload.h"

#include <HTTPClient.h>

namespace {
constexpr int TIMEOUT_MS = 20000;   // a 2 MB upload over a weak Wi-Fi can take a while
}

bool ClipUpload::send(const char *host, int port, const char *token, const String &node, int fps, int triggerFrame, int gasRaw,
                      const uint8_t *data, size_t length, String *error) {
  const String url = "http://" + String(host) + ":" + String(port) + "/api/clips?node=" + node + "&fps=" + String(fps) +
                     "&trigger_frame=" + String(triggerFrame) + "&gas=" + String(gasRaw);
  HTTPClient http;
  http.setTimeout(TIMEOUT_MS);
  if (!http.begin(url)) {
    *error = "bad server address";
    return false;
  }
  http.addHeader("Content-Type", "application/octet-stream");
  if (token[0] != '\0') {
    http.addHeader("Authorization", String("Bearer ") + token);
  }
  const int code = http.POST(const_cast<uint8_t *>(data), length);   // the library takes a non-const pointer but only reads it
  if (code == 201) {
    http.end();
    return true;
  }
  *error = code > 0 ? "the server answered " + String(code) + ": " + http.getString() : String("no answer: ") + HTTPClient::errorToString(code);
  http.end();
  return false;
}
