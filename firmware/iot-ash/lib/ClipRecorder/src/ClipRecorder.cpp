#include "ClipRecorder.h"

ClipRecorder::ClipRecorder(CameraSource &camera, int fps, int preFrames, int postFrames, size_t slotBytes)
    : camera_(camera), fps_(fps), preFrames_(preFrames), postFrames_(postFrames), slotBytes_(slotBytes),
      slots_(preFrames + postFrames) {}

bool ClipRecorder::begin() {
  ring_ = static_cast<uint8_t *>(ps_malloc(static_cast<size_t>(slots_) * slotBytes_));          // ps_malloc: the 8 MB PSRAM
  clip_ = static_cast<uint8_t *>(ps_malloc(static_cast<size_t>(slots_) * (slotBytes_ + 4)));    // + 4 bytes of length per picture
  lengths_ = new size_t[slots_]();
  if (ring_ == nullptr || clip_ == nullptr) {
    Serial.printf("Clips: not enough PSRAM for %d pictures of up to %u bytes. Is BOARD_HAS_PSRAM set?\n", slots_,
                  static_cast<unsigned>(slotBytes_));
    return false;
  }
  lastGoodFrameMs_ = millis();
  return true;
}

bool ClipRecorder::isHealthy() const {
  if (ring_ == nullptr) {
    return false;   // the camera or the memory did not start
  }
  // while a finished clip waits to be sent, no pictures are taken: that is not a fault
  return state_ == State::READY || millis() - lastGoodFrameMs_ < 5000;
}

void ClipRecorder::grabFrame() {
  uint8_t *slot = ring_ + static_cast<size_t>(head_) * slotBytes_;
  size_t length = 0;
  const CameraSource::Result result = camera_.copyLatest(slot, slotBytes_, &length);
  if (result == CameraSource::Result::TOO_BIG) {
    Serial.printf("Clips: a picture is bigger than %u bytes and was skipped (raise CLIP_SLOT_BYTES or the JPEG quality number)\n",
                  static_cast<unsigned>(slotBytes_));
    return;
  }
  if (result != CameraSource::Result::OK) {
    return;   // no new picture yet: try again at the next frame time
  }
  lastGoodFrameMs_ = millis();
  lengths_[head_] = length;
  head_ = (head_ + 1) % slots_;
  if (filled_ < slots_) {
    filled_++;
  }
  if (state_ == State::AFTER_TRIGGER && ++postCount_ >= postFrames_) {
    state_ = State::READY;
  }
}

void ClipRecorder::update() {
  if (ring_ == nullptr || state_ == State::READY || millis() - lastFrameMs_ < 1000UL / fps_) {
    return;
  }
  lastFrameMs_ = millis();
  grabFrame();
}

void ClipRecorder::trigger() {
  if (state_ != State::RECORDING || filled_ == 0) {
    return;   // a clip is already being made, or there is no picture to start from
  }
  triggerSlot_ = (head_ + slots_ - 1) % slots_;   // the newest picture is the one at the alarm
  beforeFrames_ = filled_ < preFrames_ ? filled_ : preFrames_;
  postCount_ = 0;
  state_ = State::AFTER_TRIGGER;
}

const uint8_t *ClipRecorder::clipBytes(size_t *length) {
  // the first picture of the clip: (beforeFrames_ - 1) pictures back from the alarm, wrapping around the ring
  int slot = (triggerSlot_ + slots_ - (beforeFrames_ - 1)) % slots_;
  size_t at = 0;
  for (int i = 0; i < frameCount(); i++) {
    const uint32_t size = static_cast<uint32_t>(lengths_[slot]);
    memcpy(clip_ + at, &size, 4);   // the ESP32 is little-endian, which is what the server expects
    memcpy(clip_ + at + 4, ring_ + static_cast<size_t>(slot) * slotBytes_, size);
    at += 4 + size;
    slot = (slot + 1) % slots_;
  }
  *length = at;
  return clip_;
}

void ClipRecorder::releaseClip() {
  state_ = State::RECORDING;
  lastGoodFrameMs_ = millis();   // the upload may have taken seconds without pictures: do not read that as a dead camera
}
