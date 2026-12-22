// World outfits (Wardrobe Studio, Immersive version): which worn pieces come off for an outfit. All rights reserved.
#pragma once

#include <algorithm>
#include <cstdint>
#include <vector>

namespace wearrules {
constexpr uint32_t hash(const char* s, const char* front = "") {
    uint32_t h = 0;
    for (const char* t : {front, s})
        for (; *t; ++t) h += uint8_t(*t), h += h << 10, h ^= h >> 6;
    h += h << 3, h ^= h >> 11;
    return h + (h << 15);
}

inline constexpr const char* kOff[] = {
    "undies", "bras", "lingerie", "swimsuit", "shirts", "tshirts", "tanktops", "sweatshirts", "hoodies", "jackets", "coats", "vests",
    "gilets", "dress", "costume", "cycling", "pants", "shorts", "skirts", "shoes", "boots", "socks", "gloves", "armortorso", "armorarm",
    "armorleg", "hats", "helmets", "masks", "goggles", "bandanas", "wraps", "neckwear", "badges", "pins", "patches", "beltbuckles",
    "beltattachments", "suspenders", "aprons", "backpacks", "handbags", "slings", "bagstraps", "lights", "wings", "anklets"};

inline constexpr uint32_t kOffMore[] = {
    0x96B79275u  , 0x908852AFu  , 0xF964BFB7u  , 0x62835DE4u, 0x5AE6B7F8u  ,
    0x723DF010u  , 0x93D8D754u  , 0x206F73E8u  , 0x25584DB6u  ,
    hash("gorehead"), hash("mannequinhead"), hash("legacyped")};

inline constexpr uint32_t kSkinOrGarment[] = {hash("basetops"), hash("basebottoms")};
constexpr uint32_t kArmour = hash("armortorso");

inline bool nails(uint32_t category) { return category == hash("fingernails") || category == 0xC9469A2Bu; }

inline bool comesOff(uint32_t category) {
    for (const char* n : kOff)
        if (category == hash(n) || category == hash(n, "alt") || category == hash(n, "proxy")) return true;
    return std::find(std::begin(kOffMore), std::end(kOffMore), category) != std::end(kOffMore);
}
struct Piece { uint32_t item, category; };

inline std::vector<uint32_t> takeOff(const std::vector<Piece>& worn, const std::vector<uint32_t>& outfit, const std::vector<uint32_t>& base, bool armour) {
    std::vector<uint32_t> off;
    for (const Piece& p : worn) {
        const bool skin = p.category == kSkinOrGarment[0] || p.category == kSkinOrGarment[1];
        if (!p.item || !(skin ? !base.empty() : comesOff(p.category)) || (armour && p.category == kArmour)) continue;
        if (std::find(base.begin(), base.end(), p.item) != base.end()) continue;
        if (std::find(outfit.begin(), outfit.end(), p.item) != outfit.end() || std::find(off.begin(), off.end(), p.item) != off.end()) continue;
        off.push_back(p.item);
    }
    return off;
}

inline std::vector<Piece> backOn(const std::vector<Piece>& base, const std::vector<Piece>& worn, const std::vector<uint32_t>& off) {
    std::vector<Piece> out;
    for (const Piece& b : base)
        if (b.item && b.category &&
            std::none_of(worn.begin(), worn.end(), [&](const Piece& w) { return (w.item == b.item || w.category == b.category) && std::find(off.begin(), off.end(), w.item) == off.end(); }))
            out.push_back(b);
    return out;
}
constexpr uint32_t kWornSlot = 0x9D26590Du, kBaseSlot = 0x3DB5F65Au;

inline bool everyday(uint32_t active) {
    switch (active) {
        case kWornSlot:
        case 0xFEFD631Du: case 0x563E915Au: case 0x6D89BEDCu: case 0xE251A9C6u: case 0xFD375F91u:
        case 0x9DC7A0B3u: case 0xB8A05664u: case 0xCA6379EAu: case 0x880274E1u: case 0x9C0B9D3Bu: return true;
        default: return false;
    }
}
inline std::vector<uint32_t> missing(const std::vector<Piece>& worn, const std::vector<uint32_t>& want) {
    std::vector<uint32_t> out;
    for (uint32_t w : want)
        if (std::none_of(worn.begin(), worn.end(), [&](const Piece& p) { return p.item == w; })) out.push_back(w);
    return out;
}
}
