// Wardrobe Studio: script calls for the pages beside the wardrobe (salon.cpp, tattoopage.cpp). The code stands at the end of
// nativeshop.cpp, because the hooks are that file's: one MinHook, one hook on each game function. All rights reserved.
#pragma once
#include "common.h"

namespace pagecall {
struct TypeId { uint32_t index; uint64_t hash; const char* name; };
struct Found { uint64_t holder = 0; int32_t index = -1; uint64_t record = 0; bool running = false; };

using Step = void (*)(uint64_t thread);
const char* refused();

bool arm(Step step, uint64_t onlyThread = 0);
void disarm();
bool inStep();

const char* prepare(uint64_t thread);
uint64_t shared();
uint64_t scriptbase();
uint64_t gcCount();
bool call(uint64_t thread, uint64_t program, uint32_t offset, const char* what, const uint64_t* args, uint32_t argc, uint64_t ret[4],
          uint32_t retc, bool quiet = false);

const char* find(const TypeId& type, Found* out);

uint64_t object(const Found& f);
uint64_t f64(uint64_t p);
uint32_t f32(uint64_t p);
uint8_t f8(uint64_t p);
uint64_t typeHash(uint64_t object);

struct Keys { int turn; bool left, right, standIn; };
Keys keys();
void keysOff();
}
