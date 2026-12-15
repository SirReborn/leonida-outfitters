// Wardrobe Studio: WardrobeStudio.ini beside the .asi. All rights reserved.
#pragma once
#include "common.h"

namespace cfg {
extern bool nativeShopTeleport;

extern bool turnKeysBlock;

extern bool turnKeysGuard;

extern int autoAddPerSecond;

extern bool autoAddEnabled;

void load();
}
