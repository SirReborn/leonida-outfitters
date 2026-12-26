// Wardrobe Studio: WardrobeStudio.ini beside the .asi. All rights reserved.
#pragma once
#include "common.h"

namespace cfg {
extern bool nativeShopTeleport;

extern bool pages;
extern bool choiceBox;
extern bool ownRoom;
extern int roomBrightness;
extern bool pageCounts;
extern bool manyCash;
extern bool mouseZoom;
extern bool zoomPresets;
extern bool realSalonViews;
extern bool viewAgain;
extern bool leftHandView;
extern bool turnKeysBlock;

extern bool turnKeysGuard;

extern int truekeysArrows;

extern int autoAddPerSecond;

extern bool autoAddEnabled;

extern bool keepVest;
extern bool takeOffAny;
extern bool hideBody;
extern bool ownLashes;
extern bool salonWords;
extern bool noFiller;
extern bool takeOffAll;
extern bool mannequinHeads;
extern bool helmetsStay;
extern bool ownWorn;
extern bool wearAnything;
extern bool ringCamera;
extern bool tattooReplace;
extern bool keepSaved;

extern bool wearStyle;

extern bool details;
extern int perf;
void load();
}
