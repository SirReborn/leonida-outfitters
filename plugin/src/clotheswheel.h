// Wardrobe Studio: the clothes you wear on the gear wheel, behind the vest on the items page. All rights reserved.

#pragma once
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <iterator>

#include "scriptcode.h"

namespace clotheswheel {

inline scriptcode::Patch g_kind{0x6EB40, 8, {0xC2, 0x1E, 0x0F, 0x3C, 0x2D, 0xE9, 0xFA, 0x19}, {}, false, scriptcode::kGamemodes};
constexpr uint8_t kKindSix[8] = {0xC2, 0xDB, 0x94, 0xA7, 0xB6, 0xE9, 0xFA, 0x19};
static_assert(scriptcode::operand(6, 0) == 0xDB && scriptcode::operand(0xFF, 0) == 0x1E);

constexpr uint32_t kAround = 0x6EAB2, kAroundEnd = 0x6EB4F;
constexpr uint64_t kAroundSum = 0xBB521D98D941C17Full;
constexpr uint32_t kAsks = 0x6EA5B;
constexpr uint32_t kStyleAsks = 0x11EAC1;
constexpr uint32_t kPressFrom = 0x1FA2BF, kPressTo = 0x1FA2CA;

#include "sectionbytes.inc"
constexpr int kPlaces = int(std::size(g_all));
static_assert(kPlaces == int(std::size(kAll)));
constexpr uint32_t kPageNumber = 0x40CA3F25;
constexpr int kClothesPage = 2, kItemsPage = 1;
constexpr int kFillWaits = 10;

inline uint64_t sumOf(const Around& a, const uint8_t* code) {
    uint64_t s = 0xCBF29CE484222325ull;
    const auto in = [&](const scriptcode::Patch& p, uint32_t i) { return p.name == a.program && i >= p.offset && i < p.offset + p.size; };
    for (uint32_t i = a.from; i < a.to; ++i)
        if (!in(g_fill, i) && std::none_of(std::begin(g_all), std::end(g_all), [&](const auto& p) { return in(p, i); })) s = (s ^ code[i]) * 0x100000001B3ull;
    return s;
}

inline uint64_t aroundSum(const uint8_t* code) {
    uint64_t s = 0xCBF29CE484222325ull;
    for (uint32_t i = kAround; i < kAroundEnd; ++i)
        if (i < g_kind.offset || i >= g_kind.offset + g_kind.size) s = (s ^ code[i]) * 0x100000001B3ull;
    return s;
}

enum Kind : uint8_t { kNone, kTop, kJacket, kGloves, kPants, kShoes, kNeck, kWrist, kBag, kKinds };
inline const char* nameOf(int kind) {
    constexpr const char* names[] = {"?", "top", "jacket", "gloves", "pants", "shoes", "neckwear", "wristwear", "bag"};
    return names[kind > 0 && kind < kKinds ? kind : 0];
}

static_assert(std::size(kSegment) == kKinds);
constexpr uint32_t kFirstGroup = 11;
constexpr uint32_t kNoKind = 0xFFFFFFFF;
constexpr uint32_t kNoBottom = 2, kNoTop = 4, kAddShoes = 0x80;
struct Category { uint32_t id; Kind kind; uint32_t covers; };
constexpr Category kCategories[] = {
    {0xB7174333, kTop, kNoTop},
    {0x3F50F104, kTop, kNoTop},
    {0x1B3E549C, kTop, kNoTop},
    {0x690FFEE0, kTop, kNoTop},
    {0x70D4BE6A, kTop, kNoTop},
    {0x96B79275, kTop, kNoTop},
    {0x34596CE1, kTop, kNoTop},
    {0xE067789F, kTop, kNoTop | kNoBottom},
    {0xAC82AD6B, kTop, kNoTop | kNoBottom},
    {0x1FA32872, kTop, kNoTop | kNoBottom},
    {0x908852AF, kTop, kNoTop | kNoBottom},
    {0x596DBAB8, kTop, kNoTop | kNoBottom},
    {0xF6D4976D, kTop, kNoTop | kNoBottom},
    {0xB82D0DBA, kJacket, 0},
    {0xE06D30CE, kJacket, 0},
    {0xAC641C9A, kJacket, 0},
    {0x485EE834, kJacket, 0},
    {0xEABE0032, kGloves, 0},
    {0x1D4C528A, kPants, kNoBottom},
    {0x917311A8, kPants, kNoBottom},
    {0xA0E3AB7F, kPants, kNoBottom},
    {0x4E347DC1, kPants, kNoBottom},
    {0xD7C6BADD, kShoes, kAddShoes},
    {0x777EC6EF, kShoes, kAddShoes},
    {0x5FC29285, kNeck, 0},
    {0x284F1925, kNeck, 0},
    {0x30A19102, kNeck, 0},
    {0x7FE84E9E, kWrist, 0},
    {0xE42FA6F7, kWrist, 0},
    {0x192E2C0B, kWrist, 0},
    {0xA0D27180, kBag, 0},
};
constexpr const Category* find(uint32_t category) {
    for (const Category& c : kCategories) if (c.id == category) return &c;
    return nullptr;
}
constexpr bool kMixed(Kind k) { return k == kNeck || k == kWrist; }
constexpr Kind kindOf(uint32_t category) { const Category* c = find(category); return c ? c->kind : kNone; }
constexpr uint32_t coversOf(uint32_t category) { const Category* c = find(category); return c ? c->covers : 0; }

constexpr uint32_t kWheels[] = {0x9925C067, 0xB8F8D0AE, 0xAA762282, 0xD49A5421, 0x05CB9F45, 0x7A4CDFC3, 0xBF718B3A, 0x7505EF42, 0xBCC9A791, 0xF8BB65BE};
constexpr uint32_t kHead = 0x3D1D8833;
constexpr bool wheelsOwn(uint32_t category, bool heads = false) {
    for (const uint32_t c : kWheels) if (c == category) return true;
    return heads && category == kHead;
}

struct Piece {
    uint32_t kit = 0, style = 0, category = 0;
    bool operator==(const Piece&) const = default;
};
struct Row { uint32_t kit, style, category, flags; };

constexpr int kMostWorn = 24, kMostOff = 32, kMostOfKind = 4;
struct Offer {
    Piece worn[kMostWorn], off[kMostOff];
    int worns = 0, offs = 0;
    const Piece* find(uint32_t kit) const {
        for (int i = 0; i < worns; ++i) if (worn[i].kit == kit) return &worn[i];
        for (int i = 0; i < offs; ++i) if (off[i].kit == kit) return &off[i];
        return nullptr;
    }
    void addOff(const Piece& p) {
        if (offs < kMostOff && std::none_of(off, off + offs, [&](const Piece& o) { return o.kit == p.kit; })) off[offs++] = p;
    }

    void pressed(uint32_t kit, bool on) {
        for (int i = 0; i < worns; ++i) if (on || worn[i].kit == kit) addOff(worn[i]);
    }
};

struct Given { int worn = 0, off = 0, noRoom = 0; };

inline Given fill(Row* rows, int n, const Offer* offer, bool section = false, bool heads = false) {
    const auto group = [&](int kind) { return section ? kFirstGroup + kSegment[kind] : 0u; };
    Given given;
    Row kept[kMostWorn + kMostOff];
    bool isOff[kMostWorn + kMostOff] = {};
    int count = 0;
    if (offer)
        for (int kind = 1; kind < (section ? kKinds : kNeck); ++kind) {
            for (int i = 0; i < n; ++i) {
                const Row& r = rows[i];
                if (!r.kit || kindOf(r.category) != kind || !offer->find(r.kit) || given.worn >= kMostWorn) continue;
                if (std::any_of(kept, kept + count, [&](const Row& k) { return k.kit == r.kit; })) continue;
                kept[count++] = {r.kit, r.style, group(kind), r.flags}, ++given.worn;
            }
            for (int i = 0; i < offer->offs; ++i) {
                const Piece& p = offer->off[i];
                if (kindOf(p.category) != kind || std::any_of(rows, rows + n, [&](const Row& r) { return r.kit == p.kit; })) continue;
                isOff[count] = true, kept[count++] = {p.kit, p.style, group(kind), 0}, ++given.off;
            }
        }
    int room = 0;
    for (int i = 0; i < n; ++i) room += !wheelsOwn(rows[i].category, heads);
    while (count > room) {
        int last = count - 1;
        while (last > 0 && !isOff[last]) --last;
        std::copy(kept + last + 1, kept + count, kept + last);
        std::copy(isOff + last + 1, isOff + count, isOff + last);
        --count, --given.off, ++given.noRoom;
    }
    for (int i = 0, at = 0; i < n; ++i)
        if (!wheelsOwn(rows[i].category, heads)) rows[i] = at < count ? kept[at++] : Row{0, 0, section ? kNoKind : 0, 0};
    return given;
}

constexpr bool sameSort(uint32_t a, uint32_t b) { return kindOf(a) == kindOf(b) && (a == b || !kMixed(kindOf(a))); }
struct Memory {
    Piece off[kMostOff];
    int n = 0;
    bool has(uint32_t kit) const { return std::any_of(off, off + n, [&](const Piece& p) { return p.kit == kit; }); }
    bool remove(uint32_t kit) {
        Piece* end = std::remove_if(off, off + n, [&](const Piece& p) { return p.kit == kit; });
        const bool was = end != off + n;
        n = int(end - off);
        return was;
    }
    void add(const Piece& p) {
        if (!p.kit || !kindOf(p.category)) return;
        remove(p.kit);
        int same = 0;
        Piece all[kMostOff + 1] = {p};
        int m = 1;
        for (int i = 0; i < n; ++i) if (!sameSort(off[i].category, p.category) || ++same < kMostOfKind) all[m++] = off[i];
        n = std::min(m, kMostOff);
        std::copy(all, all + n, off);
    }
    bool forget(uint32_t category) {
        Piece* end = std::remove_if(off, off + n, [&](const Piece& p) { return sameSort(p.category, category); });
        const bool was = end != off + n;
        n = int(end - off);
        return was;
    }
};

inline void write(FILE* f, const Memory (&m)[2]) {
    for (int w = 0; w < 2; ++w)
        for (int i = 0; i < m[w].n; ++i) fprintf(f, "%c %08X %08X %08X\n", "JL"[w], m[w].off[i].kit, m[w].off[i].style, m[w].off[i].category);
}
inline void read(FILE* f, Memory (&m)[2]) {
    char line[128], who[4];
    Memory back[2];
    while (fgets(line, sizeof line, f)) {
        Piece p;
        if (sscanf(line, "%3s %8x %8x %8x", who, &p.kit, &p.style, &p.category) != 4 || who[1] || (who[0] != 'J' && who[0] != 'L')) continue;
        Memory& b = back[who[0] == 'L'];
        if (p.kit && kindOf(p.category) && !b.has(p.kit) && b.n < kMostOff) b.off[b.n++] = p;
    }
    m[0] = back[0], m[1] = back[1];
}

constexpr uint64_t kPressHolds = 30000;
constexpr uint64_t kPushes = 3000;
struct Press { uint32_t kit = 0; bool on = false; uint64_t at = 0; };
enum class Did : uint8_t { off, on, pushed, failed, other };
struct Event { Did what; Piece piece; bool wasOn; };
struct Watch {
    Memory memory;
    Piece worn[kMostWorn];
    int n = -1;
    Press press[8];
    uint64_t lastOn = 0, lastPress = 0;

    const Piece* find(uint32_t kit) const {
        for (int i = 0; i < n; ++i) if (worn[i].kit == kit) return &worn[i];
        return nullptr;
    }
    void pressed(uint32_t kit, bool on, uint64_t now) {
        Press* to = press;
        for (Press& p : press) if (p.kit == kit) { to = &p; break; } else if (p.at < to->at) to = &p;
        *to = {kit, on, now};
        lastPress = now;
        if (on) lastOn = now;
    }
    Press* waits(uint32_t kit, bool on) {
        for (Press& p : press) if (kit && p.kit == kit && p.on == on) return &p;
        return nullptr;
    }

    int look(const Piece* now, int count, uint64_t time, Event* out, int most, bool& changed) {
        int events = 0;
        changed = false;
        const auto say = [&](Did what, const Piece& p, bool wasOn = false) { if (events < most) out[events++] = {what, p, wasOn}; };
        const auto within = [&](uint64_t at, uint64_t ms) { return at && time - at < ms; };
        count = std::min(count, kMostWorn);
        const auto on = [&](uint32_t kit) { return std::any_of(now, now + count, [&](const Piece& p) { return p.kit == kit; }); };
        if (n >= 0) {
            for (int i = 0; i < n; ++i) {
                const Piece& was = worn[i];
                if (on(was.kit)) continue;
                if (Press* p = waits(was.kit, false)) memory.add(was), changed = true, say(Did::off, was), *p = {};
                else if (within(lastOn, kPushes)) memory.add(was), changed = true, say(Did::pushed, was);
            }

            if (!within(lastPress, kPressHolds))
                for (int i = 0; i < count; ++i)
                    if (!find(now[i].kit) && !memory.has(now[i].kit) && memory.forget(now[i].category)) changed = true, say(Did::other, now[i]);
        }
        for (int i = 0; i < count; ++i) {
            if (Press* p = waits(now[i].kit, true)) say(Did::on, now[i]), *p = {};
            if (memory.remove(now[i].kit)) changed = true;
        }
        std::copy(now, now + count, worn);
        n = count;
        for (Press& p : press)
            if (p.kit && time - p.at >= kPressHolds) say(Did::failed, {p.kit, 0, 0}, p.on), p = {};
        return events;
    }
};

inline uint64_t q(uint64_t p) { return *reinterpret_cast<const uint64_t*>(p); }
inline bool standsAt(uint64_t thread, uint32_t offset) {
    const uint64_t frame = thread < 0x10000 ? 0 : q(thread + 0x48);
    if (frame < 0x10000) return false;
    const uint64_t program = q(frame + 8);
    return program >= 0x10000 && *reinterpret_cast<const uint32_t*>(program + 0x10) == scriptcode::kGamemodes && q(frame) == q(program + 0xE8) + offset;
}

inline bool pressOf(uint64_t thread, uint32_t item, bool& on) {
    if (thread < 0x10000) return false;
    const uint64_t low = q(thread + 0x38);
    uint64_t frame = q(thread + 0x48);
    if (low < 0x10000) return false;
    for (int i = 0; i < 6 && frame >= low; ++i, frame -= 0x38) {
        const uint64_t program = q(frame + 8);
        if (program < 0x10000 || *reinterpret_cast<const uint32_t*>(program + 0x10) != scriptcode::kGamemodes) continue;
        const uint64_t at = q(frame) - q(program + 0xE8);
        if (at < kPressFrom || at > kPressTo) return false;
        const uint64_t args = q(frame + 0x10), entry = args < 0x10000 ? 0 : q(args);
        if (entry < 0x10000 || *reinterpret_cast<const uint32_t*>(entry + 0x38) != item) return false;
        on = uint32_t(q(args + 8)) != 0;
        return true;
    }
    return false;
}
}
