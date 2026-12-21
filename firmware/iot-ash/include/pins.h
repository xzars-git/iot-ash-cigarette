/**
 * Which GPIO each part of THIS project is wired to. include/ is for headers like this one: they describe this one project,
 * not a part you could reuse elsewhere. Change a wire, change one number here.
 */
#pragma once

#include <CameraSource.h>   // for the CameraPins type

constexpr int GAS_PIN = 1;   // MQ-135 AO through the 10 k + 20 k divider. In Arduino names this pin is A0.
constexpr int LED_PIN = 48;  // the on-board RGB LED (a WS2812). If it never lights, your board may use GPIO38 instead.

// The camera: the 14 pins the ESP32-S3-CAM boards wire to the OV2640 / OV5640 (the board's pinout picture in
// references/esp32-s3-cam-board/ shows them as CAM_*). Do not use these GPIOs for anything else.
constexpr CameraPins CAMERA_PINS = {
    15,                          // xclk
    4, 5,                        // sda, scl (the camera's control bus)
    11, 9, 8, 10, 12, 18, 17, 16,  // d0 to d7 (Y2 to Y9)
    6,                           // vsync
    7,                           // href
    13,                          // pclk
};

// ADC2 (GPIO11 to 20) stops working while Wi-Fi is on, so the sensor must be on ADC1 (GPIO1 to 10). The build fails if not.
static_assert(GAS_PIN >= 1 && GAS_PIN <= 10, "GAS_PIN must be an ADC1 pin (GPIO1 to 10): ADC2 does not work while Wi-Fi is on");
