// Wardrobe Studio: the wardrobe and the stores add no clothes of their own. All rights reserved.
#pragma once

namespace nofill {
void tick();
void tookOff();

void offAtWheel(int lead, unsigned kit, unsigned covers);
void onAtWheel(int lead, unsigned kit);
void onUnload(bool processExit);
}
