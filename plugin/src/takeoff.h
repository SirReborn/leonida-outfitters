// Wardrobe Studio: every worn piece can be taken off; saved outfits are kept; the log line about what is worn and owned.
// All rights reserved.
#pragma once
#include "common.h"

namespace takeoff {
void tick();
void pageOpens();
unsigned wornStyle(const Ped& p, unsigned kit);
int wornKits(const Ped& p, unsigned* out, int most);
unsigned long long wornSum(const Ped& p);
void trueMarks(bool on);
using VestRecord = void (*)(unsigned vest, bool worn);
void onVestRecord(VestRecord to);
bool hookMarks();
void onUnload(bool processExit);
}
