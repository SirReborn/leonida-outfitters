// Wardrobe Studio, our own tattoo page: a new tattoo takes off the ones it really covers. All rights reserved.
#pragma once
#include "common.h"
#include "pagecall.h"

#include <vector>

namespace tattooreplace {
const char* words(uint32_t label);
void stale();
bool dropLooks(uint64_t thread, const pagecall::Found& page, bool keepFocus);
void begin();
void tick(uint32_t focus, bool stands);
void step(uint64_t thread, const pagecall::Found& page);
void end(const char* why);
bool covers(uint32_t a, uint32_t b);
bool known(uint32_t item);
std::vector<uint32_t> around(uint32_t item);
int count();
uint32_t id(int i);
bool wears(uint32_t item);
bool hasText(uint32_t label);
bool takeAll(const std::vector<uint32_t>& worn);
bool takingAll();
bool canTake();
uint64_t service(const pagecall::Found& page, uint64_t type);
}
