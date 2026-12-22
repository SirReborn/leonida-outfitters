// Wardrobe Studio: the visit to the studio spot that the pause menu's Wardrobe row makes. All rights reserved.
#pragma once
#include "common.h"

namespace studio {
void load();
void openShopFromPause();

void tick();

struct Page {
    const char* name;
    const char* sorry;
    bool (*start)();
    bool (*busy)();
    bool (*up)();
    bool (*over)();
    bool (*seated)();
    bool (*again)() = nullptr;
};
bool visit(const Page& page);
void adopt(const Page& page);
bool away();
bool moved();
bool lost();
}
