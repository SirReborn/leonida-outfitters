// Wardrobe Studio: the floor under the player for a page of the game (floorrule.h has the why). All rights reserved.
#pragma once
#include "common.h"
#include "floorrule.h"

#include <cmath>

namespace floorhere {

inline floorrule::Floor under(const Ped& p, const Vector3& middle, bool placed, float known = NAN) {
    float ground = NAN, height = NAN;
    if (!placed && !floorrule::fits(middle.z, known)) {
        alignas(16) float at[4] = {}, normal[4] = {};
        if (MISC::GET_GROUND_Z_AND_NORMAL_FOR_3D_COORD(middle, reinterpret_cast<Any>(at), reinterpret_cast<Any>(normal))) ground = at[0];
        if (!floorrule::fits(middle.z, ground)) height = ENTITY::GET_ENTITY_HEIGHT_ABOVE_GROUND(p, FALSE);
    }
    return floorrule::under(middle.z, placed, known, ground, height, ws::who(p) != "Lucia");
}
}
