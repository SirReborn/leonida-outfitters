// Wardrobe Studio: keeps the answer a game script is waiting for while a step of ours runs. All rights reserved.
#pragma once
#include <windows.h>

#include <cstdint>
#include <cstring>

namespace keptanswer {
struct Call { const uint64_t* args; uint64_t* ret; int32_t argc, retc; };
struct Kept { uint64_t* at = nullptr; int32_t n = 0; uint64_t v[4] = {}; };
inline bool keep(const void* call, Kept* k) {
    __try {
        const auto* c = static_cast<const Call*>(call);
        if (!c || c->retc < 0 || c->retc > 4 || (c->retc && !c->ret)) return false;
        for (int32_t i = 0; i < c->retc; ++i) k->v[i] = c->ret[i];
        k->at = c->ret;
        k->n = c->retc;
        return true;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
inline bool giveBack(const Kept& k) {
    __try {
        bool changed = false;
        for (int32_t i = 0; i < k.n; ++i) {
            changed |= k.at[i] != k.v[i];
            k.at[i] = k.v[i];
        }
        return changed;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
}
