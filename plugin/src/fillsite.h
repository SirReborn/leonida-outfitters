#pragma once
// Where and how nofill.cpp stands in the game's look fill (2026-12-22).
// VISE and Kerosene compare the first 16 bytes of the look fill (0x2772770) before they dress anyone, and refuse all live
// dressing (hair, make-up) when a jump stands there. So we hook the instruction that reads the flags for the first time, 0x40
// further in: mov eax,[rbp+98h]. DO NOT move this back to the function's start.
// There: rsi = CPed*, r8 = item key, [rbp+98h] = flags (every later read is from there too), [rbp+68h] = return address, rsp aligned.
#include <windows.h>
#include <cstdint>
#include <cstring>

namespace fillsite {
constexpr uint64_t kFill = 0x2772770, kSite = kFill + 0x40;

constexpr uint8_t kSiteGame[] = {0x8B, 0x85, 0x98, 0x00, 0x00, 0x00, 0x4D, 0x89, 0xC6, 0x84, 0xC0};

using Flags = uint32_t (*)(uint64_t ped, const void* item, uint32_t flags, uint64_t from);

struct Stub {
    uint8_t* code = nullptr;
    void** onward = nullptr;
    volatile LONG64* flags = nullptr;
    uint8_t* same = nullptr;
};

inline bool build(Stub& s, Flags f) {
    auto* page = static_cast<uint8_t*>(VirtualAlloc(nullptr, 0x2000, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE));
    if (!page) return false;
    uint8_t *data = page + 0x1000, *p = page;
    auto put = [&](std::initializer_list<uint8_t> b) { for (uint8_t x : b) *p++ = x; };
    auto rel = [&](const uint8_t* to) { const int32_t v = int32_t(to - (p + 4)); memcpy(p, &v, 4); p += 4; };
    put({0x51, 0x52, 0x41, 0x50, 0x41, 0x51});
    put({0x48, 0x83, 0xEC, 0x20});
    put({0x48, 0x89, 0xF1});
    put({0x4C, 0x89, 0xC2});
    put({0x44, 0x8B, 0x85, 0x98, 0x00, 0x00, 0x00});
    put({0x4C, 0x8B, 0x4D, 0x68});
    put({0xFF, 0x15}); rel(data);
    put({0x89, 0x85, 0x98, 0x00, 0x00, 0x00});
    put({0x48, 0x83, 0xC4, 0x20});
    put({0x41, 0x59, 0x41, 0x58, 0x5A, 0x59});
    put({0xFF, 0x25}); rel(data + 8);
    s.same = p;
    put({0x44, 0x89, 0xC0, 0xC3});
    memcpy(data, &f, 8);
    DWORD old = 0;
    if (!VirtualProtect(page, 0x1000, PAGE_EXECUTE_READ, &old)) return false;
    FlushInstructionCache(GetCurrentProcess(), page, 0x1000);
    s.code = page;
    s.flags = reinterpret_cast<volatile LONG64*>(data);
    s.onward = reinterpret_cast<void**>(data + 8);
    return true;
}
inline void letGo(const Stub& s) { if (s.flags) InterlockedExchange64(s.flags, reinterpret_cast<LONG64>(s.same)); }
}
