// Wardrobe Studio: wardrobe_locations.json beside the .asi: the studio spots and the way back. All rights reserved.
#pragma once
#include "common.h"

namespace store {
struct Spot {
    bool set = false;
    float x = 0, y = 0, z = 0, heading = 0;
    std::string name;
    bool builtIn = false;
};

void load();
Spot studio();
Spot returnPoint();
void setReturnPoint(const Spot& s);
bool returnPointThisRun();
}
