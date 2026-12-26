// Wardrobe Studio: how the page of one of the game's own salons is known while the game runs it. All rights reserved.
#pragma once
#include <atomic>
#include <bit>

#include "pagecall.h"
#include "scriptcode.h"

namespace salonpage {
constexpr uint32_t kTick = 0x05B0F7, kTickEnd = 0x05B29E;
inline const scriptcode::Patch kTickCode{kTick, 16, {0x37, 0xAB, 0xC7, 0x03, 0x8B, 0xAD, 0xC6, 0x06, 0x85, 0xB0, 0x17, 0xAA, 0x5E, 0xE9, 0xFA, 0xA0}};
constexpr uint64_t kPage = 0x621F871517D46182ull, kScene = 0xEA6BA1171ED1D9DDull;

inline bool runs(uint64_t c) { return int32_t(pagecall::f32(c + 0x40)) == -2 && pagecall::typeHash(pagecall::f64(c + 0x108)) == kScene; }

struct Now {
    int32_t state = -1;
    bool menu = false;
    uint32_t flags = 0, bits = 0, item = 0, level = 0;
    float heading = 0.f, at[3] = {};
    uint64_t copyType = 0, shown[2] = {}, stylist[2] = {}, twin[2] = {};
    bool stands() const { return state == 3 && menu && !(bits & 32); }
};
struct Seen {
    std::atomic<uint32_t> serial{0};
    Now now;
    int frame = -9;
    uint64_t was = 0;
    std::atomic<uint32_t> looks{0}, unread{0}, ticks{0}, salons{0}, running{0}, code{0};
};
inline Seen g_seen;

inline void publish(const Now& n) {
    g_seen.serial.fetch_add(1);
    std::atomic_thread_fence(std::memory_order_seq_cst);
    g_seen.now = n;
    std::atomic_thread_fence(std::memory_order_seq_cst);
    g_seen.serial.fetch_add(1);
}
inline bool done() { return g_seen.frame == pagecall::frame(); }

inline void note(const pagecall::Frame& f) {
    using pagecall::f32, pagecall::f64;
    g_seen.ticks++;
    if (done() || pagecall::typeHash(f.arg0) != kPage) return;
    g_seen.salons++;
    const uint64_t c = f.arg0;
    if (!runs(c)) {
        if (c == g_seen.was) g_seen.was = 0, publish(Now{});
        return;
    }
    if (!scriptcode::isGame(f.program, kTickCode)) return void(g_seen.code++);
    g_seen.running++;
    const uint64_t scene = f64(c + 0x108), fsm = f64(c + 0x18), copy = f64(scene + 0xF8), stylist = f64(scene + 0x100);
    const auto real = [](uint64_t at) { return std::bit_cast<float>(f32(at)); };
    Now n;
    n.state = fsm ? pagecall::f8(fsm + 0x28) : -1;
    n.menu = f64(c + 0x78) != 0;
    n.flags = f32(scene + 0x50), n.bits = f32(scene + 0x80), n.item = f32(scene + 0xAC), n.level = f32(scene + 0xA4);
    n.heading = real(scene + 0x18);
    for (int i = 0; i < 3; ++i) n.at[i] = real(scene + 0x28 + 4 * i);
    n.copyType = pagecall::typeHash(copy);
    for (int i = 0; i < 2; ++i) {
        n.shown[i] = f64(copy + 0x50 + 8 * i);
        if (stylist) n.stylist[i] = f64(stylist + 0x20 + 8 * i), n.twin[i] = f64(stylist + 0x30 + 8 * i);
    }
    g_seen.frame = pagecall::frame();
    g_seen.was = c;
    publish(n);
}

inline bool take(uint32_t* serial, Now* to) {
    const uint32_t s = g_seen.serial.load();
    if (s == *serial || (s & 1)) return false;
    std::atomic_thread_fence(std::memory_order_seq_cst);
    const Now n = g_seen.now;
    std::atomic_thread_fence(std::memory_order_seq_cst);
    if (g_seen.serial.load() != s) return false;
    *serial = s, *to = n;
    return true;
}
}
