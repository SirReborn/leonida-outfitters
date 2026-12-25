// Wardrobe Studio: the wardrobe page remembers what is below each of its sections. All rights reserved.
#pragma once
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <unordered_map>
#include <vector>

#include "scriptcode.h"

namespace pagecount {

constexpr uint32_t kFn = 0x78BF8A, kFrom = 0x78C04B;
constexpr uint8_t kSize = 102;
constexpr uint32_t kAsk = kFrom + 22, kTell = kFrom + 89;
constexpr uint32_t kFromBuild = 0x78C128, kFromFocus = 0x895CD1;
#define WS_OP(v, place) scriptcode::operand(uint8_t(v), place)
#define WS_CALL_OURS 0x1F, 0xCD, 0xD5, 0xBD, 0x67, 0x99, WS_OP(2, 4), WS_OP(1, 5)
#define WS_OBJECT 0x19, 0xB7
constexpr uint8_t kGame[kSize] = {
    0x19, 0xB7, 0xDD, 0x0B, 0x11, 0x2C, 0xD5, 0x19, 0xB7, 0x1A, 0x90, 0x97, 0x23, 0x25, 0x19, 0xB7, 0xDD, 0x0B, 0x97, 0x23, 0x61, 0x19, 0xB7, 0xDD, 0x0B, 0x97,
    0x23, 0xCC, 0x19, 0xB7, 0xDD, 0x0B, 0x97, 0x23, 0xA8, 0x19, 0xB7, 0xDD, 0x0B, 0x97, 0x23, 0x4D, 0x19, 0xB7, 0xF6, 0xC2, 0x1E, 0x0F, 0x3C, 0xAD, 0x11, 0x2C,
    0xB1, 0x19, 0xB7, 0xDD, 0x0B, 0xB0, 0x17, 0xE0, 0x5E, 0x67, 0x67, 0x85, 0x11, 0x2C, 0x85, 0x03, 0x8B, 0x85, 0xC6, 0x06, 0x9D, 0xB7, 0x8C, 0x19, 0xB7, 0x06,
    0x16, 0x85, 0x7B, 0x73, 0x72, 0xC1, 0x73, 0x93, 0x85, 0x5E, 0x1A, 0x90, 0xDD, 0x0B, 0x1A, 0x90, 0x68, 0x40, 0xDB, 0x8D, 0x32, 0xBA, 0x80, 0x1E};
constexpr uint8_t kOurs[kSize] = {
    WS_OBJECT, 0x1A, 0x90, 0x97, 0x23, 0x25,
    WS_OBJECT, 0xF6, 0xC2, 0x1E, 0x0F, 0x3C, 0xAD, 0x11, 0x2C, 0xB1,
    0xDD, 0x0B, WS_OBJECT, WS_CALL_OURS,
    0xD7, 0x32, WS_OP(70, 0),
    0x03, 0x8B, 0x85, 0xC6, 0x06, 0x9D, 0xB7, 0x8C, WS_OBJECT,
    0x06, 0x16, 0x85, 0x7B, 0x73, 0x72, 0xC1, 0x73, 0x93, 0x85, 0x5E, 0x1A, 0x90, 0xDD, 0x0B, 0x1A, 0x90,
    WS_OBJECT, 0x4C, 0xFE, WS_OP(4, 0), 0xD7, 0x32, WS_OP(10, 0),
    0x68, 0x40, 0xDB, 0x8D, 0x32, 0xBA, 0x69, 0x19, WS_OP(7, 0),
    0x68, 0x40, 0xDB, 0x8D, 0x32, WS_OP(0x1A, 3),
    0x80, 0x1E,
    0xDD, 0x0B, WS_OBJECT, WS_CALL_OURS, 0x80, 0x1E,
    0x69, 0x19, WS_OP(1, 0)};
static_assert(WS_OP(2, 4) == 0x0B && WS_OP(1, 5) == 0xB5 && WS_OP(0x1C, 3) == 0xBA && WS_OP(0x1A, 3) == 0xF4 && WS_OP(4, 0) == 0x11 && WS_OP(51, 0) == 0x9A &&
              WS_OP(87, 0) == 0xD6);

constexpr uint32_t kTabFn = 0x6D2EB1, kTabFrom = 0x6D2EFF, kTabAsk = kTabFrom + 4, kTabTell = kTabFrom + 49;
constexpr uint8_t kTabSize = 65;
constexpr uint8_t kTabGame[kTabSize] = {
    0x19, 0xB7, 0xDD, 0x0B, 0xB0, 0x17, 0xE0, 0x5E, 0x67, 0x67, 0x85, 0x11, 0x2C, 0x85, 0x19, 0xB7, 0xDD, 0x0B, 0x97, 0x23, 0xD5, 0x19, 0xB7, 0xDD, 0x0B, 0x97,
    0x23, 0x30, 0x19, 0xB7, 0xDD, 0x0B, 0x97, 0x23, 0x9F, 0x03, 0x8B, 0xF5, 0xB7, 0x8C, 0x19, 0xB7, 0x06, 0x16, 0x85, 0xDB, 0x69, 0x4A, 0xC1, 0x73, 0x93, 0x85,
    0x5E, 0x1A, 0x90, 0xDD, 0x0B, 0x1A, 0x90, 0x68, 0x40, 0xDB, 0x8D, 0x32, 0xC7};
constexpr uint8_t kTabOurs[kTabSize] = {
    0xDD, 0x0B, WS_OBJECT, WS_CALL_OURS,
    0xD7, 0x32, WS_OP(54, 0),
    0x03, 0x8B, 0xF5, 0xB7, 0x8C, 0x19, 0xB7, 0x06, 0x16, 0x85, 0xDB, 0x69, 0x4A, 0xC1, 0x73,
    0x93, 0x85, 0x5E, 0x1A, 0x90, 0xDD, 0x0B, 0x1A, 0x90, 0x68, 0x40, 0xDB, 0x8D, 0x32, 0xC7,
    0xDD, 0x0B, WS_OBJECT, WS_CALL_OURS, 0x80, 0x1E,
    0x69, 0x19, WS_OP(1, 0), 0x69, 0x19, WS_OP(1, 0)};
#undef WS_OP
#undef WS_CALL_OURS
#undef WS_OBJECT
static_assert(kSize <= scriptcode::kMost);

struct Answer {
    int32_t count = 0, price = 0;
    uint8_t allOwned = 0, kit = 0, worn = 0, sale = 0, flag = 0;
    bool operator==(const Answer&) const = default;
};
struct Tab {
    uint8_t stock = 0, reduced = 0, fresh = 0;
    bool operator==(const Tab&) const = default;
};
struct Host {
    bool (*read)(uint64_t at, void* to, size_t n) = nullptr;
    double (*now)() = nullptr;
    uint64_t (*thread)() = nullptr;
    uint64_t (*page)() = nullptr;
    uint64_t (*signature)(uint32_t inventory) = nullptr;
    int32_t (*frame)() = nullptr;
};
struct Native { uint64_t* args; uint64_t* ret; int32_t count; };

constexpr uint32_t kCheckEvery = 32, kCheckTabs = 64;
constexpr double kQuietMs = 500, kCalmMs = 120;
constexpr uint32_t kCategory = 0xBAEE5C24u;
constexpr size_t kMostNodes = 4096;

struct Frame { uint32_t asked = 0, known = 0, walked = 0, checked = 0, ahead = 0; int64_t pieces = 0, spared = 0, piecesAhead = 0; double ms = 0, msAhead = 0;
               uint32_t tabs = 0, tabsKnown = 0, tabsAhead = 0; double tabMs = 0; };
struct Section { uint32_t key; int depth; bool done; };

enum Reason { kFine, kNoKey, kNoPage, kOtherMenu, kOtherType, kBusy, kNoSignature, kJustChanged, kReasons };
constexpr const char* kReasonText[kReasons] = {"", "caller not known", "page not there yet", "another menu", "another shop type", "purchase or put-on under way", "wardrobe not readable", "wardrobe just changed"};
struct State {
    Host h;
    std::atomic<bool> live{false};
    bool bad = false;
    uint64_t code = 0, program = 0;
    uint32_t type = 0;
    std::atomic<uint32_t> looked{0};
    std::unordered_map<uint32_t, Answer> known;
    uint64_t sig = 0;
    int32_t sigFrame = INT32_MIN;
    double quietUntil = 0, askedAt = 0;
    uint32_t hits = 0, forgot = 0, notKept = 0;
    bool aheadCall = false;
    struct { uint64_t object = 0, thread = 0; uint32_t key = 0, looked = 0; bool keep = false, check = false, ahead = false, tab = false; double at = 0; Answer was; Tab tabWas; } open;
    std::unordered_map<uint32_t, Tab> tabs;
    std::vector<uint32_t> tabsTried;
    uint32_t tabHits = 0, tabsChanged = 0;
    bool tabsIn = false;
    uint32_t refused[kReasons] = {};
    char values[kReasons][200] = {};
    Frame now, sum;
    std::vector<Section> list;
    size_t next = 0;
    uint64_t listFrom = 0;
    char wrong[220] = {};
};
inline State g;
inline std::atomic_flag g_busy = ATOMIC_FLAG_INIT;

template <class T> T rd(uint64_t p) { T v{}; return g.h.read(p, &v, sizeof v) ? v : T{}; }
inline uint64_t ptr(uint64_t p) { return rd<uint64_t>(p); }

inline void forget(bool quiet) {
    if (!g.known.empty()) ++g.forgot;
    g.known.clear();
    g.open.keep = g.open.check = false;
    g.next = 0;
    for (Section& s : g.list) s.done = false;
    if (quiet) g.quietUntil = g.h.now() + kQuietMs;
}

inline Reason steady(uint64_t page, uint64_t p0) {
    if (rd<uint32_t>(page + 0x48) & 3) { forget(true); return kBusy; }
    const int32_t frame = g.h.frame();
    if (frame != g.sigFrame) {
        const uint64_t inventory = ptr(ptr(p0 + 8) + 0x28), sig = inventory ? g.h.signature(rd<uint32_t>(inventory + 8)) : 0;
        g.sigFrame = frame;
        if (sig != g.sig) {
            const bool first = !g.sig;
            forget(!first);
            g.sig = sig;
        }
    }
    return !g.sig ? kNoSignature : g.h.now() < g.quietUntil ? kJustChanged : kFine;
}

inline bool ourType(uint64_t model) { return model && rd<uint32_t>(model + 0x10) == g.type; }

inline Reason ours(uint64_t page, uint64_t p0) {
    const uint64_t model = ptr(page + 0xB8);
    return !page || !p0 || !model ? kNoPage : ptr(ptr(p0 + 8) + 0x40) != model ? kOtherMenu : !ourType(model) ? kOtherType : kFine;
}
inline bool refuse(Reason why, uint64_t page, uint64_t p0, uint32_t key, uint64_t caller) {
    if (!g.refused[why]++) {
        const uint64_t model = ptr(page + 0xB8), data = ptr(p0 + 8), inventory = ptr(data + 0x28);
        snprintf(g.values[why], sizeof g.values[why], "key %08X caller %llX page %llX p0 %llX model %llX / %llX type %08X (ours %08X) flags %X inventory %llX id %X sum %llX", key,
                 (unsigned long long)caller, (unsigned long long)page, (unsigned long long)p0, (unsigned long long)model, (unsigned long long)ptr(data + 0x40), rd<uint32_t>(model + 0x10), g.type,
                 rd<uint32_t>(page + 0x48), (unsigned long long)inventory, rd<uint32_t>(inventory + 8), (unsigned long long)g.sig);
    }
    return false;
}

inline Answer answerOf(uint64_t o) {
    Answer a;
    a.count = rd<int32_t>(o + 0x18), a.price = rd<int32_t>(o + 0x2C);
    a.kit = rd<uint8_t>(o + 0x1C), a.worn = rd<uint8_t>(o + 0x1D), a.allOwned = rd<uint8_t>(o + 0x28), a.sale = rd<uint8_t>(o + 0x30), a.flag = rd<uint8_t>(o + 0x31);
    return a;
}
inline void write(uint64_t o, const Answer& a) {
    auto* p = reinterpret_cast<uint8_t*>(o);
    memcpy(p + 0x18, &a.count, 4), memcpy(p + 0x2C, &a.price, 4);
    p[0x1C] = a.kit, p[0x1D] = a.worn, p[0x28] = a.allOwned, p[0x30] = a.sale, p[0x31] = a.flag;
}

inline bool ask(uint64_t th, uint64_t frame, uint64_t object) {
    g.open = {};
    const uint64_t args = ptr(frame + 0x10), p0 = ptr(args);
    if (!object || ptr(object + 0x10) != p0) return false;
    const uint64_t page = g.h.page();
    ++g.now.asked;
    g.open.object = object, g.open.thread = th, g.open.looked = g.looked, g.open.ahead = g.aheadCall, g.open.at = g.h.now();
    uint64_t at = 0;
    if (g.aheadCall) {
        const uint32_t gap = 1;
        memcpy(reinterpret_cast<uint8_t*>(object) + 0x0C, &gap, 4);
        g.open.key = rd<uint32_t>(args + 8);
    } else {
        g.askedAt = g.open.at;
        const uint64_t before = frame - 0x38, theirs = ptr(before + 0x10);
        at = ptr(before) - g.code;
        if (before < ptr(th + 0x38) || ptr(before + 8) != g.program) return refuse(kNoKey, page, p0, 0, at);
        g.open.key = at == kFromBuild ? rd<uint32_t>(theirs + 16) : at == kFromFocus ? rd<uint32_t>(theirs + 24) : 0;
    }
    Reason why = !g.open.key ? kNoKey : ours(page, p0);
    if (why == kFine) why = steady(page, p0);
    if (why != kFine) return refuse(why, page, p0, g.open.key, at);
    g.open.keep = true;
    const auto it = g.known.find(g.open.key);
    if (it == g.known.end() || g.aheadCall) return false;
    if (++g.hits % kCheckEvery == 0) {
        g.open.check = true, g.open.was = it->second;
        return false;
    }
    write(object, it->second);
    ++g.now.known, g.now.spared += it->second.count;
    g.open = {};
    return true;
}

inline bool askTab(uint64_t th, uint64_t frame, uint64_t object) {
    g.open = {};
    const uint64_t args = ptr(frame + 0x10), page = ptr(args);
    if (!object || !page || ptr(object + 0x10) != page) return false;
    ++g.now.tabs;
    const uint32_t key = rd<uint32_t>(args + 16);
    g.open.object = object, g.open.thread = th, g.open.key = key, g.open.ahead = g.aheadCall, g.open.tab = true, g.open.at = g.h.now();
    if (!g.aheadCall) g.askedAt = g.open.at;
    if (!key || !ourType(ptr(page + 0xB8))) return refuse(key ? kOtherType : kNoKey, page, 0, key, kTabAsk);
    g.open.keep = true;
    const auto it = g.tabs.find(key);
    if (it == g.tabs.end() || g.aheadCall) return false;
    if (++g.tabHits % kCheckTabs == 0) {
        g.open.check = true, g.open.tabWas = it->second;
        return false;
    }
    auto* p = reinterpret_cast<uint8_t*>(object);
    p[0x18] = it->second.stock, p[0x19] = it->second.reduced, p[0x1A] = it->second.fresh;
    ++g.now.tabsKnown;
    g.open = {};
    return true;
}

inline void tell(uint64_t th, uint64_t object, bool tab) {
    const auto o = g.open;
    g.open = {};
    if (tab != o.tab) return;
    if (tab) {
        if (o.object != object || o.thread != th) return;
        if (o.ahead) ++g.now.tabsAhead;
        g.now.tabMs += g.h.now() - o.at;
        const Tab t{rd<uint8_t>(object + 0x18), rd<uint8_t>(object + 0x19), rd<uint8_t>(object + 0x1A)};
        if (o.check && !(t == o.tabWas)) ++g.tabsChanged, g.tabs.clear(), g.tabsTried.clear();
        if (o.keep) g.tabs[o.key] = t;
        return;
    }
    if (!o.object || o.object != object || o.thread != th) return;
    const Answer a = answerOf(object);
    const double ms = g.h.now() - o.at;
    if (o.ahead) ++g.now.ahead, g.now.piecesAhead += a.count, g.now.msAhead += ms;
    else ++g.now.walked, g.now.pieces += a.count, g.now.ms += ms;
    if (o.check) {
        ++g.now.checked;
        Answer seen = o.was;
        seen.flag = a.flag;
        if (a == seen && !(a == o.was)) forget(false);
        else if (!(a == o.was) && g.looked == o.looked) {
            snprintf(g.wrong, sizeof g.wrong, "section %08X: pieces %d / %d, all owned %u / %u, worn %u / %u, price %d / %d, kit %u / %u, reduced %u / %u, flag %u / %u (known / the game's)",
                     o.key, o.was.count, a.count, o.was.allOwned, a.allOwned, o.was.worn, a.worn, o.was.price, a.price, o.was.kit, a.kit, o.was.sale, a.sale, o.was.flag, a.flag);
            g.bad = true, g.live = false;
            g.known.clear();
            return;
        }
    }
    if (g.looked != o.looked) { ++g.notKept; g.known.erase(o.key); return; }
    if (!o.keep || (o.ahead && a.count <= 0)) return;
    g.known[o.key] = a;
}

inline bool answer(void* call) {
    if (!g.live.load(std::memory_order_relaxed)) return false;
    const auto* c = static_cast<const Native*>(call);
    if (c->count != 2 || !c->ret || c->args[0]) return false;
    const uint64_t th = g.h.thread(), frame = th ? ptr(th + 0x48) : 0, at = frame ? ptr(frame) - g.code : 0;
    if ((at != kAsk && at != kTell && at != kTabAsk && at != kTabTell) || ptr(frame + 8) != g.program) return false;
    c->ret[0] = 0;
    if (g_busy.test_and_set(std::memory_order_acquire)) return true;
    if (at == kAsk) c->ret[0] = ask(th, frame, c->args[1]);
    else if (at == kTabAsk) c->ret[0] = askTab(th, frame, c->args[1]);
    else tell(th, c->args[1], at == kTabTell);
    g_busy.clear(std::memory_order_release);
    return true;
}

inline void readNodes(uint64_t node, int depth) {
    const uint64_t kids = ptr(node + 0x18);
    const uint32_t n = kids ? rd<uint32_t>(kids + 8) : 0;
    if (!n || n > 512 || rd<uint32_t>(kids + 0x10) != 8 || depth > 8) return;
    for (uint32_t i = 0; i < n && g.list.size() < kMostNodes; ++i) {
        const uint64_t kid = ptr(kids + 0x28 + 8ull * i), about = ptr(kid + 0x10);
        const uint32_t key = rd<uint32_t>(about + 8);
        if (key && rd<uint32_t>(about + 0x0C) != kCategory) g.list.push_back({key, depth, false});
        readNodes(kid, depth + 1);
    }
}

inline uint32_t aheadTab(uint64_t* pageOut, uint32_t* index) {
    if (!g.live || !g.tabsIn || g.h.now() - g.askedAt < kCalmMs) return 0;
    const uint64_t page = g.h.page(), model = ptr(page + 0xB8);
    if (!ourType(model)) return 0;
    const uint64_t kids = ptr(ptr(model + 0x18) + 0x18), shown = ptr(model + 0x30), places = ptr(shown + 8);
    const uint32_t n = shown ? rd<uint32_t>(shown + 0x10) : 0, all = kids ? rd<uint32_t>(kids + 8) : 0;
    if (!n || n > 64 || n > rd<uint32_t>(places + 8) || rd<uint32_t>(places + 0x10) != 4 || rd<uint32_t>(kids + 0x10) != 8) return 0;
    for (uint32_t i = 0; i < n; ++i) {
        const uint32_t at = rd<uint32_t>(places + 0x28 + 4ull * i);
        const uint64_t about = at < all ? ptr(ptr(kids + 0x28 + 8ull * at) + 0x10) : 0;
        const uint32_t key = rd<uint32_t>(about + 8);
        if (!key || rd<uint32_t>(about + 0x0C) != kCategory || g.tabs.count(key)) continue;
        bool tried = false;
        for (const uint32_t k : g.tabsTried) tried |= k == key;
        if (tried) continue;
        g.tabsTried.push_back(key);
        *pageOut = page, *index = i;
        return key;
    }
    return 0;
}

inline uint32_t ahead(uint64_t* p0out) {
    if (!g.live) return 0;
    const uint64_t page = g.h.page(), p0 = ptr(ptr(page + 0x68) + 8);
    if (ours(page, p0) != kFine || steady(page, p0) != kFine || g.h.now() - g.askedAt < kCalmMs) return 0;
    const uint64_t top = ptr(ptr(page + 0xB8) + 0x18);
    const uint64_t from = uint64_t(rd<uint32_t>(ptr(top + 0x10) + 8)) + 1;
    if (g.list.empty() && top && from != g.listFrom) {
        g.listFrom = from;
        readNodes(top, 0);
        std::vector<Section> sorted;
        for (int d = 0; d <= 9; ++d)
            for (const Section& s : g.list) if (s.depth == d) sorted.push_back(s);
        g.list.swap(sorted);
    }
    for (; g.next < g.list.size(); ++g.next) {
        Section& s = g.list[g.next];
        if (s.done || g.known.count(s.key)) continue;
        s.done = true;
        *p0out = p0;
        return s.key;
    }
    return 0;
}

inline void begin(uint64_t program, uint64_t code, uint32_t type) {
    g.program = program, g.code = code, g.type = type;
    g.known.clear(), g.list.clear();
    g.next = 0, g.listFrom = 0, g.sig = 0, g.sigFrame = INT32_MIN, g.quietUntil = g.askedAt = 0;
    g.hits = g.forgot = g.notKept = 0;
    g.open = {}, g.now = g.sum = Frame{};
    g.aheadCall = g.tabsIn = false;
    g.tabs.clear(), g.tabsTried.clear();
    g.tabHits = g.tabsChanged = 0;
    memset(g.refused, 0, sizeof g.refused);
    g.live = !g.bad;
}

inline bool takeFrame(Frame& f) {
    if (g_busy.test_and_set(std::memory_order_acquire)) return false;
    f = g.now, g.now = Frame{};
    g_busy.clear(std::memory_order_release);
    if (!f.asked && !f.ahead && !f.tabs) return false;
    g.sum.asked += f.asked - f.ahead, g.sum.known += f.known, g.sum.walked += f.walked, g.sum.checked += f.checked, g.sum.ahead += f.ahead;
    g.sum.pieces += f.pieces, g.sum.spared += f.spared, g.sum.piecesAhead += f.piecesAhead, g.sum.ms += f.ms, g.sum.msAhead += f.msAhead;
    g.sum.tabs += f.tabs - f.tabsAhead, g.sum.tabsKnown += f.tabsKnown, g.sum.tabsAhead += f.tabsAhead, g.sum.tabMs += f.tabMs;
    return true;
}
}
