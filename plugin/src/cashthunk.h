// Saves that hold their money as hundreds of separate cash items (a premade save that comes with a launcher: 667) crash
// the game on the wardrobe page. The page's scripts ask for the list of cash items for nearly every tile, each answer is a
// new script array of 16 bytes per item, and the 11 MB script memory is full after about 365 of them.
// This is the machine code put in front of that one native (0x516AB3462C14431D, list of owned items by item) while our
// page is open. Every other item, and cash in a normal save, goes straight to the game. After the first cash list longer
// than kCashMax, later cash requests get the native's own "nothing found" answer (returns 0, list not written), which the
// scripts read as an empty list. The save is never changed.
#pragma once
#include <cstdint>
#include <cstring>
#include <initializer_list>

namespace cashthunk {
constexpr uint32_t kCashItem = 0x7C407083;
constexpr uint8_t kCashMax = 64;
constexpr size_t kMaxLen = 0x80;

inline size_t emit(uint8_t* t, const uint8_t* orig, const uint8_t* flag, const uint8_t* skipped) {
    uint8_t* p = t;
    auto put = [&](std::initializer_list<uint8_t> b) { for (uint8_t x : b) *p++ = x; };
    auto rel = [&](const uint8_t* target, int after) {
        const int32_t v = int32_t(target - (p + 4 + after));
        memcpy(p, &v, 4);
        p += 4;
    };
    auto jump = [&](uint8_t op) { *p++ = op; return p++; };
    auto land = [&](uint8_t* from) { *from = uint8_t(p - (from + 1)); };
    put({0x53, 0x48, 0x83, 0xEC, 0x20, 0x48, 0x89, 0xCB});
    put({0x83, 0x79, 0x10, 0x00});
    uint8_t* a = jump(0x78);
    put({0x48, 0x8B, 0x01, 0x81, 0x78, 0x10});
    memcpy(p, &kCashItem, 4); p += 4;
    uint8_t* b = jump(0x75);
    put({0x80, 0x3D}); rel(flag, 1); *p++ = 0;
    uint8_t* c = jump(0x75);
    put({0xFF, 0x15}); rel(orig, 0);
    put({0x48, 0x8B, 0x43, 0x08, 0x80, 0x38, 0x00});
    uint8_t* d = jump(0x74);
    put({0x48, 0x8B, 0x03, 0x48, 0x8B, 0x40, 0x18});
    put({0x48, 0x8B, 0x00, 0x48, 0x85, 0xC0});
    uint8_t* e = jump(0x74);
    put({0x83, 0x78, 0x08, kCashMax});
    uint8_t* f = jump(0x76);
    put({0xC6, 0x05}); rel(flag, 1); *p++ = 1;
    uint8_t* g = jump(0xEB);
    land(a); land(b);
    put({0xFF, 0x15}); rel(orig, 0);
    uint8_t* h = jump(0xEB);
    land(c);
    put({0x48, 0x8B, 0x43, 0x08, 0x48, 0x83, 0x20, 0x00});
    put({0xFF, 0x05}); rel(skipped, 0);
    land(d); land(e); land(f); land(g); land(h);
    put({0x48, 0x83, 0xC4, 0x20, 0x5B, 0xC3});
    return size_t(p - t);
}
}
