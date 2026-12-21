#include "StatusDisplay.h"

#include <Arduino.h>

void StatusDisplay::update(const PartStatus *parts, int count, bool gasAlarm, bool warmingUp) {
  if (gasAlarm) {
    led_.blink(alarmColor_, alarmBlinkMs_);
    led_.update();
    return;
  }
  int broken = 0;
  for (int i = 0; i < count; i++) {
    if (!parts[i].ok) {
      broken++;
    }
  }
  if (warmingUp && broken == 0) {   // a broken part is more urgent than "still warming up", so it wins
    led_.blink(warmColor_, warmBlinkMs_);
    led_.update();
    return;
  }
  const int slot = static_cast<int>((millis() / slotMs_) % (broken > 0 ? broken : count));   // which colour this second
  if (broken == 0) {
    led_.turnOn(parts[slot].color);   // all fine: a solid colour, the next part each second
  } else {
    int seen = 0;   // the slot-th broken part
    for (int i = 0; i < count; i++) {
      if (!parts[i].ok && seen++ == slot) {
        led_.blink(parts[i].color, faultBlinkMs_);
        break;
      }
    }
  }
  led_.update();
}
