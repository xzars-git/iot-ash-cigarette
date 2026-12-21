#include "CameraSource.h"

#include "esp_camera.h"

bool CameraSource::begin(int jpegQuality, int xclkMhz) {
  camera_config_t config = {};
  config.ledc_channel = LEDC_CHANNEL_0;   // the board makes the camera's clock with this timer
  config.ledc_timer = LEDC_TIMER_0;
  config.pin_d0 = pins_.d0;
  config.pin_d1 = pins_.d1;
  config.pin_d2 = pins_.d2;
  config.pin_d3 = pins_.d3;
  config.pin_d4 = pins_.d4;
  config.pin_d5 = pins_.d5;
  config.pin_d6 = pins_.d6;
  config.pin_d7 = pins_.d7;
  config.pin_xclk = pins_.xclk;
  config.pin_pclk = pins_.pclk;
  config.pin_vsync = pins_.vsync;
  config.pin_href = pins_.href;
  config.pin_sccb_sda = pins_.sda;
  config.pin_sccb_scl = pins_.scl;
  config.pin_pwdn = -1;    // these boards wire the camera's power-down and reset pins permanently
  config.pin_reset = -1;
  config.xclk_freq_hz = xclkMhz * 1000000;   // a slower clock: the sensor makes fewer pictures a second and stays cooler
  config.pixel_format = PIXFORMAT_JPEG;   // the camera compresses each picture itself: small to keep, quick to send
  config.frame_size = FRAMESIZE_VGA;      // 640 x 480
  config.jpeg_quality = jpegQuality;
  config.fb_count = 2;                    // two picture buffers: one fills while the other is read
  config.fb_location = CAMERA_FB_IN_PSRAM;
  config.grab_mode = CAMERA_GRAB_LATEST;  // always the newest picture, never a queue of old ones

  const esp_err_t error = esp_camera_init(&config);
  if (error != ESP_OK) {
    Serial.printf("Camera: start failed (error 0x%x). Is the ribbon cable pushed in fully, with the contacts the right way round? "
                  "Is PSRAM on (build flag BOARD_HAS_PSRAM)?\n", error);
    return false;
  }
  running_ = true;
  return true;
}

CameraSource::Result CameraSource::copyLatest(uint8_t *destination, size_t capacity, size_t *length) {
  camera_fb_t *picture = esp_camera_fb_get();
  if (picture == nullptr) {
    return Result::NO_FRAME;
  }
  Result result = Result::OK;
  if (picture->len > capacity) {
    result = Result::TOO_BIG;
  } else {
    memcpy(destination, picture->buf, picture->len);
    *length = picture->len;
  }
  esp_camera_fb_return(picture);   // always give the buffer back, or the camera runs out of buffers and stops
  return result;
}
