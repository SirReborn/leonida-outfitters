// Wardrobe Studio: what the salon page does with a press on a brow or lash tile, for the log. All rights reserved.
#pragma once
#include "common.h"
#include "pagecall.h"

namespace salonpress {

void tick(const pagecall::Found& page, bool stands, const Ped& me, const Ped& copy, uint32_t item, uint32_t cls);
void end();
}
