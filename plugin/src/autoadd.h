// Wardrobe Studio: gives the player the pieces our catalog adds, the way the game's own script does. All rights reserved.
#pragma once
namespace autoadd {
void load();

void wearing(const unsigned* items, int n, const char* why, bool (*priced)(unsigned) = nullptr);

void atWardrobe(const unsigned* items, int n);

int markedWorn(int inventory, unsigned item, unsigned* slot);
void tick();
bool running();
int percent();
bool clothesLoaded();
unsigned char* unlockFlag(unsigned item);
bool owned(unsigned item);
void checkPage();
}
