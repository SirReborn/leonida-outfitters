// Wardrobe Studio: the wardrobe's own room, built from the game's props under the map. All rights reserved.
#pragma once
#include "store.h"

namespace room {
void load();
bool open(const Ped& p);
void prepare();
void ahead(bool page);
void hurry();
void rest();
void close();
bool inside();
bool making();
int props();
bool madeAhead();
bool byTheGame();
bool real();
void sweep();
void tick();

enum class Place { Barber, Tattoo };
struct Seat {
    bool on = false;
    bool fromSet = false;
    Object chair{}, stool{};
    float at[3] = {};
    float heading = 0.f;
    float x = 0.f, y = 0.f;
};
bool chairInSet(Place what);
bool lend(Place what, const Ped& p, Seat* s);
void giveBack(Seat* s);
void middle(const Ped& p);

constexpr const char* kChairVar = "WARDROBESTUDIO_SALON_CHAIR";
constexpr const char* kTattooChairVar = "WARDROBESTUDIO_TATTOO_CHAIR";
constexpr const char* kTattooStoolVar = "WARDROBESTUDIO_TATTOO_STOOL";
void helperMain();
constexpr int kHelpers = 6;
}
