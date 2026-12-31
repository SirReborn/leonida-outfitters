// Wardrobe Studio: the rules of the section Saved Outfits on our clothes page (savedoutfits.cpp), without the game (tests\savedoutfits.cpp). All rights reserved.
#pragma once
#include <cstdint>
#include <string>

namespace savedrule {
constexpr uint32_t kNode = 0xC2C6A68B;
constexpr uint32_t kMenuJason = 0xC5EC48EB, kMenuLucia = 0x424C6125;
constexpr int kMost = 63;
constexpr uint32_t kCurrentItem = 0x0088E160;
constexpr uint32_t kCurrent = 0x8C5DDAC7  , kSave = 0x8C25CDB8  ;

constexpr uint32_t kWear = 0xF4CA9D83  , kWearing = 0x5898D934  , kNotWearing = 0xCD49B9A5  , kNotOwned = 0x5177B66C  ,
                   kCannot = 0x5D2FD5C1  , kNotSaved = 0x9C5A4851  , kOutfitWord = 0x10027653  ;
constexpr uint32_t kOutfit = 0xCBE62F7C, kNameAndNumber = 0x740DD39B  , kEmpty = 0x21D06C01, kSaveNow = 0x94FC7A4E  ,
                   kDelete = 0xCBD0ECE1;

constexpr uint32_t kTextPage = 0x5AF5;
constexpr uint32_t textName(int row, int turn) { return kTextPage << 16 | uint32_t(row & 63) << 6 | uint32_t(turn & 63); }
constexpr bool isText(uint32_t name) { return name >> 16 == kTextPage && (name & 0xFFFF) < 4096; }
constexpr int rowOf(uint32_t name) { return int(name >> 6 & 63); }

struct Slot {
    uint32_t item = 0, hash = 0;
    uint32_t set = 0xFFFFFFFF;
    int pieces = 0;
    uint64_t sum = 0;
    uint32_t label = 0;
    int number = 0;
    bool worn = false;
    bool filled() const { return uint16_t(set) != 0xFFFF && pieces > 0; }
    bool same(const Slot& o) const { return hash == o.hash && filled() == o.filled() && pieces == o.pieces && sum == o.sum; }
};

inline void order(const Slot* s, int n, int* to) {
    int at = 0;
    for (int i = 0; i < n; ++i) if (s[i].filled()) to[at++] = i;
    for (int i = 0; i < n; ++i) if (!s[i].filled()) to[at++] = i;
}
inline int rowOfPlace(const int* to, int rows, int place) {
    for (int r = 0; r < rows; ++r) if (to[r] == place) return r;
    return -1;
}
inline int firstEmpty(const Slot* s, int n) {
    for (int i = 0; i < n; ++i) if (!s[i].filled()) return i;
    return -1;
}

inline std::string words(const Slot& s, const char* name, const char* pattern) {
    std::string n = name ? name : "";
    if (n.empty()) return n;
    if (s.number == 0 && s.label != kOutfit && s.label) return n;
    std::string t = pattern ? pattern : "";
    const size_t a = t.find("~1~");
    if (a == std::string::npos || t.find("~2~") == std::string::npos) return n + " " + std::to_string(s.number + 1);
    t.replace(a, 3, n);
    t.replace(t.rfind("~2~"), 3, std::to_string(s.number + 1));
    return t;
}

enum class Do : uint8_t { kLeave  , kPress, kHold };

constexpr uint32_t kSelectButton = 0xAE6E6837  , kSaveButton = 0x17E51BF4  , kHoldButton = 0xE3EC0718  , kOptions = 0x82D633CD  ;
constexpr Do button(uint32_t b, uint32_t back, uint32_t exit) {
    return b == back || b == exit ? Do::kLeave : b == kHoldButton ? Do::kHold : Do::kPress;
}
constexpr bool wears(uint32_t b) { return b != kSaveButton && b != kOptions; }

constexpr uint32_t wordsFor(bool current, bool filled, bool worn, bool owned, bool saved, bool room, uint32_t notSaved) {
    if (filled) return worn ? kWearing : kNotWearing;
    if (!owned) return kNotOwned;
    return !current ? 0 : saved || !room ? kCannot : notSaved;
}

enum class Act : uint8_t { kWear, kSave, kDelete };
struct Facts {
    bool page = false, looks = false, service = false, code = false;
    bool partner = false;
    uint32_t pageWho = 0, who = 0;
    uint32_t state = 0;
    bool filled = false;
    bool same = false;
    bool strips = false;
    bool owned = false;
    bool settled = true;
    bool saved = false;
    bool items = false;
};
constexpr uint32_t kBusy = 1 | 2, kDeaf = 64 | 128;
constexpr const char* refusal(Act a, const Facts& f) {
    if (!f.page) return "the page went";
    if (!f.looks) return "the page's scene, copy or preview is not there yet or of another type";
    if (!f.code) return "the game's function is not as expected";
    if (f.partner) return "the page dresses the partner";
    if (!f.who || f.pageWho != f.who) return "the page is about another character than the player";
    if (f.state & kDeaf) return "the page is closing or zoomed in";
    if (f.state & kBusy) return "the page is busy with a purchase or a put-on";
    if (a != Act::kDelete && !f.service) return "the clothes service is not there or of another type";
    if (!f.same) return "the place holds something else than the row showed";
    if (a == Act::kSave && f.filled) return "the place is not empty";
    if (a == Act::kSave && f.saved) return "what is worn is saved already";
    if (a == Act::kSave && !f.settled) return "the clothes are still changing";
    if (a == Act::kSave && !f.owned) return "a worn piece is not owned";
    if (a != Act::kSave && !f.filled) return "the place is empty";
    if (a == Act::kWear && f.strips) return "the game would take masks and helmets out of the saved outfit now";
    if (a == Act::kDelete && !f.items) return "the wardrobe's list service was not found";
    return nullptr;
}
}
