// Wardrobe Studio: every worn piece can be taken off; saved outfits are kept; the log line about what is worn and owned.
// All rights reserved.
#pragma once
#include "common.h"

namespace takeoff {
void tick();
void pageOpens();
unsigned wornStyle(const Ped& p, unsigned kit);
int wornKits(const Ped& p, unsigned* out, int most);
struct WornPiece { unsigned kit, style, category, shown = 0; };
int wornPieces(const Ped& p, WornPiece* out, int most);
unsigned long long wornSum(const Ped& p);
void trueMarks(bool on);
bool vestOff(unsigned vest);
using VestRecord = void (*)(unsigned vest, bool worn);
using ItemRecord = void (*)(unsigned item);
void onItemRecord(ItemRecord to);
void onVestRecord(VestRecord to);
bool hookMarks();
bool headsIn();
void onUnload(bool processExit);
}
