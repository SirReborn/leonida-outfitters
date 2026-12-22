// Wardrobe Studio, our own tattoo page: while a tile is in focus the worn tattoos it will replace are gone from the page's body. All rights reserved.
#pragma once
#include "common.h"

namespace tattoohide {
void on();
void tick(uint32_t focus, bool stands, const Ped& body);
void stop(const char* why);
void off();
void unload();
}
