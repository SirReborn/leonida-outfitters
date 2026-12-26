// Wardrobe Studio: how the page of one of the game's own salons is known while the game runs it. All rights reserved.
#pragma once
#include "pagecall.h"
#include "scriptcode.h"

namespace salonpage {
constexpr uint32_t kTick = 0x05B0F7, kTickEnd = 0x05B29E;
inline const scriptcode::Patch kTickCode{kTick, 16, {0x37, 0xAB, 0xC7, 0x03, 0x8B, 0xAD, 0xC6, 0x06, 0x85, 0xB0, 0x17, 0xAA, 0x5E, 0xE9, 0xFA, 0xA0}};
constexpr uint64_t kPage = 0x621F871517D46182ull, kScene = 0xEA6BA1171ED1D9DDull;

inline bool runs(uint64_t c) { return int32_t(pagecall::f32(c + 0x40)) == -2 && pagecall::typeHash(pagecall::f64(c + 0x108)) == kScene; }

inline bool note(const pagecall::Frame& f, pagecall::Found* page) {
    if (pagecall::typeHash(f.arg0) != kPage || !runs(f.arg0) || !scriptcode::isGame(f.program, kTickCode)) return false;
    pagecall::Found p;
    p.direct = f.arg0;
    p.record = kPage;
    p.gc = pagecall::gcCount();
    if (p.gc == ~0ull) return false;

    volatile auto* const to = page;
    to->gc = ~0ull, to->record = p.record, to->direct = p.direct, to->gc = p.gc;
    return true;
}

inline bool take(const pagecall::Found& from, pagecall::Found* page) {
    const volatile auto* const at = &from;
    pagecall::Found p;
    p.gc = at->gc, p.record = at->record, p.direct = at->direct;
    if (!p.direct || !pagecall::object(p)) return false;
    *page = p;
    return true;
}
}
