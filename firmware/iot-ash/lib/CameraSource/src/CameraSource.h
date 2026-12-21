/**
 * CameraSource: the board's camera (an OV2640 or OV5640 on an ESP32-S3-CAM board) as a source of JPEG pictures.
 *
 * It starts the camera in 640 x 480 JPEG and hands out the newest picture by copying it into a buffer you give it. It knows
 * nothing about this project: the wires come in through CameraPins, so another board only needs another CameraPins.
 * The camera runs by itself (two picture buffers in the board's extra PSRAM memory); copyLatest() returns at once with the
 * newest finished picture and does not wait for the next one.
 */
#pragma once

#include <Arduino.h>

/** The camera's wires, as GPIO numbers. d0 to d7 are the 8 data lines (called Y2 to Y9 in datasheets and on board diagrams). */
struct CameraPins {
  int xclk;   // the clock the board gives to the camera
  int sda;    // the camera's small control bus (SCCB, like I2C): data
  int scl;    //                                                  clock
  int d0, d1, d2, d3, d4, d5, d6, d7;
  int vsync;  // a new picture starts
  int href;   // a line of the picture is valid
  int pclk;   // a pixel byte is ready
};

class CameraSource {
 public:
  enum class Result { OK, NO_FRAME, TOO_BIG };

  explicit CameraSource(const CameraPins &pins) : pins_(pins) {}

  /** Call once in setup(). jpegQuality: 10 (sharp, big files) to 30 (soft, small files). xclkMhz: the camera's clock (10 to 20; lower is cooler and slower). False when the camera does not answer. */
  bool begin(int jpegQuality, int xclkMhz);

  bool isRunning() const { return running_; }

  /** Copies the newest picture (JPEG bytes) into `destination`, and its size into `length`. TOO_BIG when it does not fit. */
  Result copyLatest(uint8_t *destination, size_t capacity, size_t *length);

 private:
  CameraPins pins_;
  bool running_ = false;
};
