// From Kerosene (MIT, LICENSE-KEROSENE.txt), shortened.
#pragma once
#include <windows.h>

#include <cstdint>
#include <string>

#include "natives.h"

namespace util {  // provided by the plugin
std::string fmt(const char* f, ...);
void log(const char* f, ...);
}  // namespace util

namespace vspawn {
bool object(uint64_t key, Vector3 pos, Object* out, std::string* why);  // waits for the game: script fiber only
}
