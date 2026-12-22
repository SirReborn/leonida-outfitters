#pragma once

#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>

#include <algorithm>
#include <cstdint>
#include <utility>
#include <vector>

namespace toastboard {

enum Owner : LONG { WardrobeStudio = 1, ViceHook = 3 };

constexpr uint8_t kToastsName[] = {0x66, 0x45, 0x49, 0x4B, 0x46, 0x76, 0x7D, 0x4B, 0x58, 0x4E, 0x58, 0x45, 0x48, 0x4F, 0x79, 0x5E, 0x5F, 0x4E, 0x43, 0x45, 0x78, 0x4F, 0x48, 0x45, 0x58, 0x44, 0x7E, 0x45, 0x4B, 0x59, 0x5E, 0x59, 0x1B};
constexpr uint8_t kCoversName[] = {0x66, 0x45, 0x49, 0x4B, 0x46, 0x76, 0x7D, 0x4B, 0x58, 0x4E, 0x58, 0x45, 0x48, 0x4F, 0x79, 0x5E, 0x5F, 0x4E, 0x43, 0x45, 0x78, 0x4F, 0x48, 0x45, 0x58, 0x44, 0x69, 0x45, 0x5C, 0x4F, 0x58, 0x59, 0x1B};
template <size_t N> HANDLE openBlock(const uint8_t (&name)[N], DWORD size) {
    static volatile uint8_t key = 0x2A;
    wchar_t w[N + 1] = {};
    for (size_t i = 0; i < N; ++i) w[i] = wchar_t(name[i] ^ key);
    return CreateFileMappingW(INVALID_HANDLE_VALUE, nullptr, PAGE_READWRITE, 0, size, w);
}

constexpr int kSlots = 16;
struct Slot {
    volatile LONG64 until;
    volatile LONG64 key;
    volatile LONG seq;
    volatile LONG owner;
};
struct Board {
    volatile LONG seq;
    Slot slots[kSlots];
};

inline Board* board() {
    static Board* b = []() -> Board* {
        HANDLE h = openBlock(kToastsName, sizeof(Board));
        if (!h) return nullptr;
        return static_cast<Board*>(MapViewOfFile(h, FILE_MAP_ALL_ACCESS, 0, 0, sizeof(Board)));
    }();
    return b;
}

inline LONG64 nowMs() { return LONG64(GetTickCount64()); }

inline void clearOwner(LONG owner) {
    Board* b = board();
    if (!b) return;
    for (Slot& s : b->slots)
        if (s.owner == owner) InterlockedExchange64(&s.until, 0);
}

inline bool add(LONG owner, LONG64 key, LONG64 ms) {
    Board* b = board();
    if (!b) return false;
    const LONG64 t = nowMs();
    for (Slot& s : b->slots) {
        const LONG64 old = s.until;
        if (old > t) continue;
        if (InterlockedCompareExchange64(&s.until, t + ms, old) != old) continue;
        InterlockedExchange64(&s.key, key);
        InterlockedExchange(&s.owner, owner);
        InterlockedExchange(&s.seq, InterlockedIncrement(&b->seq));
        return true;
    }
    return false;
}

inline void refresh(LONG owner, LONG64 key, LONG64 ms) {
    if (Board* b = board())
        for (Slot& s : b->slots)
            if (s.owner == owner && s.key == key && s.until > nowMs()) InterlockedExchange64(&s.until, nowMs() + ms);
}
inline void drop(LONG owner, LONG64 key) {
    if (Board* b = board())
        for (Slot& s : b->slots)
            if (s.owner == owner && s.key == key) InterlockedExchange64(&s.until, 0);
}

inline std::vector<std::pair<LONG64, int>> places(LONG owner) {
    std::vector<std::pair<LONG64, int>> out;
    Board* b = board();
    if (!b) return out;
    const LONG64 t = nowMs();
    struct Live { LONG seq; LONG owner; LONG64 key; };
    std::vector<Live> live;
    for (const Slot& s : b->slots)
        if (s.until > t) live.push_back({s.seq, s.owner, s.key});
    std::sort(live.begin(), live.end(), [](const Live& a, const Live& c) { return a.seq > c.seq; });
    for (size_t i = 0; i < live.size(); ++i)
        if (live[i].owner == owner) out.emplace_back(live[i].key, int(i));
    return out;
}

constexpr int kCoverOwners = 6, kParts = 3;
constexpr LONG64 kCoverMs = 250;
struct Cover {
    volatile LONG64 until;
    volatile float x, y, w, h;
};
struct Covers {
    Cover c[kCoverOwners * kParts];
};
inline Covers* covers() {
    static Covers* b = []() -> Covers* {
        HANDLE h = openBlock(kCoversName, sizeof(Covers));
        if (!h) return nullptr;
        return static_cast<Covers*>(MapViewOfFile(h, FILE_MAP_ALL_ACCESS, 0, 0, sizeof(Covers)));
    }();
    return b;
}

inline void cover(LONG owner, int part, float x, float y, float w, float h) {
    Covers* b = covers();
    if (!b || owner < 1 || owner > kCoverOwners || part < 0 || part >= kParts || w <= 0.f || h <= 0.f) return;
    Cover& c = b->c[(owner - 1) * kParts + part];
    c.x = x, c.y = y, c.w = w, c.h = h;
    InterlockedExchange64(&c.until, nowMs() + kCoverMs);
}

inline float clearLeft(float x, float y, float w, float h, float gap) {
    Covers* b = covers();
    if (!b) return x;
    const LONG64 t = nowMs();
    for (int pass = 0; pass < kCoverOwners * kParts; ++pass) {
        bool moved = false;
        for (const Cover& c : b->c) {
            if (c.until <= t) continue;
            const float cx = c.x, cy = c.y, cw = c.w, ch = c.h;
            if (x < cx + cw && x + w > cx && y < cy + ch && y + h > cy) x = cx + cw + gap, moved = true;
        }
        if (!moved) break;
    }
    return x;
}

}
