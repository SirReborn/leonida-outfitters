// The performance monitor's board for our other plugins (WorldOutfits and so on). All rights reserved.
#pragma once
#include <windows.h>
#include <intrin.h>
#include <cstdint>
#include <cstring>
#include <cwchar>

namespace perfshare {
constexpr LONG kMagic = 0x31465250;
constexpr int kRows = 16;
struct Row { volatile LONG taken; char name[36]; volatile LONG64 calls, ticks, worst; };
struct Board { volatile LONG magic, on; Row row[kRows]; };

inline Board* board() {
    static Board* const b = [] {
        wchar_t name[64];
        swprintf(name, 64, L"Local\\WardrobeStudio-perf-%lu", GetCurrentProcessId());
        const HANDLE h = CreateFileMappingW(INVALID_HANDLE_VALUE, nullptr, PAGE_READWRITE, 0, sizeof(Board), name);
        auto* p = h ? static_cast<Board*>(MapViewOfFile(h, FILE_MAP_ALL_ACCESS, 0, 0, sizeof(Board))) : nullptr;
        if (p) InterlockedCompareExchange(&p->magic, kMagic, 0);
        return p && p->magic == kMagic ? p : nullptr;
    }();
    return b;
}
struct Place {
    const char* name;
    Row* row = nullptr;
    explicit Place(const char* n) : name(n) {}
    Row* use() {
        if (row) return row;
        Board* b = board();
        for (int i = 0; b && i < kRows; ++i) {
            Row& r = b->row[i];
            if (r.taken == 2 && strncmp(r.name, name, sizeof r.name - 1) == 0) return row = &r;
            if (InterlockedCompareExchange(&r.taken, 1, 0) != 0) continue;
            strncpy(r.name, name, sizeof r.name - 1);
            InterlockedExchange(&r.taken, 2);
            return row = &r;
        }
        return nullptr;
    }
};
struct Timer {
    Row* r;
    uint64_t t0 = 0;
    explicit Timer(Place& p) : r(board() && board()->on ? p.use() : nullptr) { if (r) t0 = __rdtsc(); }
    ~Timer() {
        if (!r) return;
        const LONG64 t = LONG64(__rdtsc() - t0);
        ++*const_cast<LONG64*>(&r->calls);
        *const_cast<LONG64*>(&r->ticks) += t;
        if (t > r->worst) r->worst = t;
    }
};
}
