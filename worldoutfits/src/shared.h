// World outfits (Wardrobe Studio, Immersive version): helpers. All rights reserved.
#pragma once

#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>

#include <algorithm>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <functional>
#include <string>
#include <vector>

#include "natives.h"

namespace util {
std::string fmt(const char* f, ...);
void notify(const char* f, ...);
void log(const char* f, ...);
std::string lower(std::string s);
std::string trim(const std::string& s);
double now();

uint32_t joaat(const char* s);
uint64_t modelKey(const std::string& name);
}

namespace jobs {
bool post(const char* label, std::function<void()> fn);
bool busy();
size_t queued();
const char* current();
void workerMain();
}

namespace vspawn {
bool vehicle(uint64_t key, Vector3 pos, float heading, Vehicle* out, std::string* why);
bool ped(uint64_t key, Vector3 pos, float heading, Ped* out, std::string* why);
bool object(uint64_t key, Vector3 pos, Object* out, std::string* why);
bool giveItem(const Ped& p, uint32_t item, int count, std::string* why);
bool giveItemRaw(const Ped& p, uint32_t item, uint64_t c3, uint64_t c4, uint64_t c5, std::string* why);
int slot();
}
