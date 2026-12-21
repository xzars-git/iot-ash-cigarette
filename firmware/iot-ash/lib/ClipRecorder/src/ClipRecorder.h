/**
 * ClipRecorder: always remembers the last few seconds of camera pictures, so when something happens it can save the seconds
 * BEFORE it as well. That is the point of a replay: a gas sensor reacts some seconds after the smoke starts, so who caused it is
 * in the pictures before the alarm.
 *
 *     RECORDING ──trigger()──▶ AFTER_TRIGGER (keeps recording `postFrames` more) ──▶ READY ──releaseClip()──▶ RECORDING
 *
 * It keeps a ring of fixed slots in the board's PSRAM (no allocation while running, so the memory cannot fragment). The clip is
 * the `preFrames` pictures up to and including the trigger, then `postFrames` after it. clipBytes() gives them in the format the
 * server expects (server/ashserver/clips.py): each picture as a 4-byte little-endian length and the JPEG bytes.
 *
 * Call update() in every loop(): it grabs one picture each 1000/fps ms and otherwise returns at once.
 */
#pragma once

#include <Arduino.h>

#include <CameraSource.h>

class ClipRecorder {
 public:
  /** fps: pictures per second. preFrames: how many before the alarm (counting the one at the alarm). postFrames: how many after.
   * slotBytes: the biggest picture that is kept (a bigger one is skipped). */
  ClipRecorder(CameraSource &camera, int fps, int preFrames, int postFrames, size_t slotBytes);

  /** Call once in setup(): reserves the memory (about 2 x slots x slotBytes). False when there is not enough PSRAM. */
  bool begin();

  /** Call every loop(). */
  void update();

  /** Something happened now: keep the lead-up and record `postFrames` more. Ignored while a clip is already being made. */
  void trigger();

  bool isClipReady() const { return state_ == State::READY; }

  /** True while the camera delivers pictures: false when it never started, or no picture came for 5 seconds (unplugged, loose cable). */
  bool isHealthy() const;
  int fps() const { return fps_; }

  /** Number of pictures in the ready clip, and the index (from 0) of the one at the alarm. */
  int frameCount() const { return beforeFrames_ + postFrames_; }
  int triggerFrame() const { return beforeFrames_ - 1; }

  /** The ready clip in the server's format. Valid until releaseClip(). */
  const uint8_t *clipBytes(size_t *length);

  /** Done with the clip (sent or dropped): recording starts again. */
  void releaseClip();

 private:
  enum class State { RECORDING, AFTER_TRIGGER, READY };
  void grabFrame();

  CameraSource &camera_;
  int fps_;
  int preFrames_;
  int postFrames_;
  size_t slotBytes_;
  int slots_;
  uint8_t *ring_ = nullptr;      // slots_ x slotBytes_
  size_t *lengths_ = nullptr;    // the size of the picture in each slot
  uint8_t *clip_ = nullptr;      // the assembled clip, for sending
  int head_ = 0;                 // the next slot to write
  int filled_ = 0;               // how many slots hold a picture (up to slots_)
  State state_ = State::RECORDING;
  int triggerSlot_ = 0;
  int beforeFrames_ = 0;         // pictures up to and including the alarm that the clip holds
  int postCount_ = 0;
  unsigned long lastFrameMs_ = 0;
  unsigned long lastGoodFrameMs_ = 0;   // when a picture last arrived: how the camera's health is judged
};
