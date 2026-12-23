// Wardrobe Studio: a small piece of code memory above the game's image, near enough for a 32-bit offset from its start. All rights reserved.
#pragma once
#include <windows.h>

#include <cstdint>
#include <cstring>

namespace nearpage {
constexpr uint64_t kStep = 0x10000, kReach = 0x100000000ull;
constexpr size_t kTarget = 8;

inline uint64_t make(uint64_t base, uint64_t imageSize, void* to) {
    uint64_t at = (base + imageSize + kStep - 1) & ~(kStep - 1);
    const uint64_t end = base + kReach - kStep;
    while (at < end) {
        MEMORY_BASIC_INFORMATION m{};
        if (!VirtualQuery(reinterpret_cast<void*>(at), &m, sizeof m)) return 0;
        const uint64_t over = reinterpret_cast<uint64_t>(m.BaseAddress) + m.RegionSize;
        if (m.State == MEM_FREE && at + kStep <= over) {
            if (auto* p = static_cast<uint8_t*>(VirtualAlloc(reinterpret_cast<void*>(at), 0x1000, MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE))) {
                constexpr uint8_t code[kTarget] = {0xFF, 0x25, 0x02, 0x00, 0x00, 0x00, 0xCC, 0xCC};
                memcpy(p, code, sizeof code);
                memcpy(p + kTarget, &to, 8);
                DWORD old = 0;
                if (VirtualProtect(p, 0x1000, PAGE_EXECUTE_READ, &old)) {
                    FlushInstructionCache(GetCurrentProcess(), p, 16);
                    return at;
                }
                VirtualFree(p, 0, MEM_RELEASE);
                return 0;
            }
            at += kStep;
        } else {
            at = (over + kStep - 1) & ~(kStep - 1);
        }
    }
    return 0;
}

inline bool aim(uint64_t entry, void* to) {
    DWORD old = 0, ignored = 0;
    auto* at = reinterpret_cast<void*>(entry + kTarget);
    if (!entry || !VirtualProtect(at, 8, PAGE_EXECUTE_READWRITE, &old)) return false;
    InterlockedExchangePointer(static_cast<void* volatile*>(at), to);
    VirtualProtect(at, 8, old, &ignored);
    return true;
}
}
