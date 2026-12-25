// Wardrobe Studio: which brows, lashes and make-up are on, for the log (the player and the copy a page shows). All rights reserved.
#pragma once
#include <cstdint>
#include <string>

#include "common.h"
#include "config.h"

namespace facelog {
constexpr uint32_t kBrows[] = {0x7C50AD43u}, kLashes[] = {0x83A664E7u}, kColors[] = {0xBC5D1108u, 0xBB5A1E47u};
constexpr uint32_t kMakeup[] = {0xD45CC3CEu, 0x424F80A0u, 0x9F7CE58Fu, 0x83973CBAu, 0x8CBFFD53u, 0x637BC818u, 0xA9B16C2Eu};
constexpr int kMostLines = 300;

template <class Pieces, size_t N>
std::string of(const Pieces& worn, const uint32_t (&cats)[N]) {
    std::string s;
    for (const auto& p : worn)
        for (uint32_t c : cats)
            if (p.cat == c) s += ws::fmt(" %08X", p.item);
    return s.empty() ? " none" : s;
}
template <class Pieces>
std::string text(const Pieces& worn) {
    return "brows" + of(worn, kBrows) + " | lashes" + of(worn, kLashes) + " | colors" + of(worn, kColors) + " | make-up" + of(worn, kMakeup);
}

template <class Pieces>
void note(const char* who, bool copy, const Pieces& worn, std::string* last) {
    static int lines = 0;
    if (!cfg::details || lines >= kMostLines) return;
    std::string now = text(worn);
    if (now == *last) return;
    *last = now;
    ++lines;
    ws::detail("face: %s%s: %s (%u pieces)", who, copy ? ", the page's copy" : "", now.c_str(), unsigned(worn.size()));
}
}
