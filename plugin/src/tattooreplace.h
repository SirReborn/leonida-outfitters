// Wardrobe Studio, our own tattoo page: a new tattoo takes off the ones it really covers. All rights reserved.
#pragma once
#include "common.h"
#include "pagecall.h"

#include <vector>

namespace tattooreplace {
void begin();
void tick(uint32_t focus, bool stands);
void step(uint64_t thread, const pagecall::Found& page);
void end(const char* why);
bool covers(uint32_t a, uint32_t b);
bool known(uint32_t item);
std::vector<uint32_t> around(uint32_t item);
}
