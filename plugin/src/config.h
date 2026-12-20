// Wardrobe Studio: WardrobeStudio.ini beside the .asi. All rights reserved.
#pragma once
#include "common.h"

namespace cfg {
extern bool nativeShopTeleport;

extern bool turnKeysBlock;

extern bool turnKeysGuard;

extern int truekeysArrows;

extern int autoAddPerSecond;

extern bool autoAddEnabled;

extern bool keepVest;
extern bool takeOffAny;
extern bool hideBody;
extern bool noFiller;
extern bool ownWorn;
extern bool keepSaved;

extern bool wearStyle;

extern bool ownedLog;
void load();
}
