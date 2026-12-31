// Wardrobe Studio: the clothing page hands worn pieces on in the wear style that was chosen for them. All rights reserved.
#pragma once
#include "common.h"

namespace wornkits {
void tick();
using WheelAnswer = void (*)(const Ped& ped, unsigned long long array);
void onWheel(WheelAnswer to);
bool on();
void onUnload(bool processExit);
}
