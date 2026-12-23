// Saves that hold their money as hundreds of separate cash items: the wardrobe page sees ONE cash item that holds it all.
// Why: a script asks for the list of cash items for nearly every tile and adds the amounts up (shared func_00FB15, the only
// script place that asks this native for cash). Each answer is a new script array of 16 bytes per item; with 667 items the
// 11 MB script memory is full after about 365 of them and the game stops itself.
// How, only while our page is up and only when the list is longer than kNormal:
//  - list native 0x516AB3462C14431D, item cash: the real list is read, kept as numbers here and added up with the game's own
//    amount native. The script gets a list with one entry, the first cash item.
//  - amount native 0x816B3FF0E9A2B799: asked for that entry right after, it answers once with the whole sum.
// So the script comes to the same number as with the whole list, and all it does with it (can this be bought, how is it
// paid) is as in a store. Paying itself does not use these two. The save is never changed. A normal save goes straight to
// the game. When this cannot be set up, the old guard (later cash lists are empty) does its work as before.
// Every layout and argument below was read in the exe and is run against the exe's own code by tests\cashreal.cpp (2026-12-22).
#pragma once
#include <windows.h>
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <initializer_list>
#include <vector>

namespace cashsum {
constexpr uint32_t kCashItem = 0x7C407083;
constexpr uint32_t kNormal = 64;
constexpr uint32_t kHomePathset = 0x0B282A6C;
constexpr uint32_t kMost = 200000;

struct Guid { uint32_t w[4]; };
struct Call { uint64_t* args; uint64_t* ret; int32_t count; uint32_t pad; uint64_t rest[6]; };
struct Ids { uint32_t room, count; uint64_t* id; };
using Native = void (*)(Call*);
using MakeArray = void (*)(Ids*, uint64_t* out);

#pragma pack(push, 1)
struct Shared {
    uint8_t up;
    uint8_t one;
    uint8_t due;
    uint8_t old;
    uint32_t inv;
    Guid head;
    int64_t sum0;
    int64_t sum1;
    void* listOn;
    void* amountOn;
    uint64_t (*before)(Call*);
    void (*after)(Call*);
    uint32_t skipped;
    uint32_t thread;
};
#pragma pack(pop)
static_assert(offsetof(Shared, sum0) == 0x18 && offsetof(Shared, listOn) == 0x28 && offsetof(Shared, skipped) == 0x48 && offsetof(Shared, thread) == 0x4C);

struct Set {
    uint32_t inv = 0, pathset = 0;
    std::vector<Guid> items;
    double age = 0;
    int64_t sum0 = 0, sum1 = 0;
    double listAt = 0, sumAt = 0, sumCost = 0;
    bool moved = false;
};

struct State {
    Shared* s = nullptr;
    MakeArray make = nullptr;
    uint64_t base = 0;
    double (*now)() = nullptr;
    void (*first)(uint32_t items, double ms) = nullptr;
    Set sets[4];
    int next = 0;
    uint32_t longest = 0, given = 0, read = 0, added = 0;
    double worst = 0;
    bool failed = false;
    uint32_t otherThread = 0;

    uint32_t askThread = 0;
    uint64_t* askOut = nullptr;
    uint64_t was = 0;
    double dueAt = 0;
};
inline State g;
inline std::atomic_flag g_busy = ATOMIC_FLAG_INIT;
struct Turn {
    const bool mine = !g_busy.test_and_set(std::memory_order_acquire);
    ~Turn() { if (mine) g_busy.clear(std::memory_order_release); }
};

struct Code { const char* name; uint32_t rva, size, skip; uint64_t sum; };
inline constexpr Code kCode[] = {
    {"take the lock", 0x4B40, 0xC4, 0, 0xBBB9FDA590868A29ull},
    {"give the lock", 0x4D9DAB0, 0x33, 0, 0x79252BE37CD4A042ull},
    {"list native", 0x3E8B6D0, 0x5D, 16, 0x52AB83733F2994B6ull},
    {"list builder", 0x3EA5120, 0x136, 0, 0xE68BF9F7E48FED29ull},
    {"one parent of the list", 0x3EA5260, 0x203, 0, 0x0517833441B5B846ull},
    {"script array", 0x20A0AD0, 0x1F7, 0, 0x1DD483524B88D3ADull},
    {"id to guid", 0x1079700, 0x1B, 0, 0x0FD7A3ABCCC32068ull},
    {"array of a type", 0xAEB590, 0x1D, 0, 0x504EF2315FAD9A2Dull},
    {"script memory", 0x51A42F0, 0x110, 0, 0xDF86D2187774199Full},
    {"array head", 0x51A4400, 0x69, 0, 0x9117DC1772CE3C0Eull},
    {"amount native", 0x3E8A940, 0x5B, 16, 0x338E9288D6A7BC65ull},
    {"amount of one item", 0x3EA7410, 0x152, 0, 0x3DB4A5958ADFB159ull},
    {"guid to id", 0x10FF7B0, 0x27, 0, 0x0FF008295DA22C94ull},
    {"changes under way", 0x1FE58F0, 0x5A, 0, 0xD41F4EC6D7A17437ull},
};
constexpr uint32_t kLock = 0xAAD44E0, kTake = 0x4B40, kGive = 0x4D9DAB0;
constexpr uint32_t kListNative = 0x3E8B6D0, kAmountNative = 0x3E8A940, kMakeArray = 0x20A0AD0;

struct Load { uint32_t rva; uint8_t reg; };
inline constexpr Load kLoads[] = {{0x4B52, 0}, {0x51A4311, 10}, {0x51A43BE, 0}};
constexpr uint32_t kLoadSize = 9, kMostSlots = 4096;

inline void loadBytes(uint8_t* b, uint8_t reg) {
    const uint8_t c[kLoadSize] = {0x65, uint8_t(0x48 | reg >> 3 << 2), 0x8B, uint8_t((reg & 7) << 3 | 4), 0x25, 0x58, 0, 0, 0};
    memcpy(b, c, sizeof c);
}

inline bool runs(const uint8_t* p, size_t n) {
    MEMORY_BASIC_INFORMATION m;
    if (!VirtualQuery(p, &m, sizeof m) || m.State != MEM_COMMIT || m.Protect & (PAGE_GUARD | PAGE_NOACCESS)) return false;
    if (!(m.Protect & (PAGE_EXECUTE_READ | PAGE_EXECUTE_READWRITE | PAGE_EXECUTE_WRITECOPY))) return false;
    return p + n <= static_cast<const uint8_t*>(m.BaseAddress) + m.RegionSize;
}

inline const uint8_t* thunkOf(const uint8_t* p) {
    static constexpr uint8_t kNop4[] = {0x0F, 0x1F, 0x40, 0x00};
    if (p[0] != 0xE8 || memcmp(p + 5, kNop4, sizeof kNop4) != 0) return nullptr;
    int32_t rel;
    memcpy(&rel, p + 1, 4);
    return p + 5 + rel;
}

constexpr size_t kThunkSize = 17;
inline uint32_t slotOf(const uint8_t* p, uint8_t reg) {
    const uint8_t* t = thunkOf(p);
    if (!t || !runs(t, kThunkSize)) return 0;
    uint8_t want[kThunkSize];
    loadBytes(want, reg);
    want[9] = uint8_t(0x48 | reg >> 3 << 2 | reg >> 3);
    want[10] = 0x8D;
    want[11] = uint8_t(0x80 | (reg & 7) << 3 | (reg & 7));
    memcpy(want + 12, t + 12, 4);
    want[16] = 0xC3;
    uint32_t at;
    memcpy(&at, t + 12, 4);
    return memcmp(t, want, sizeof want) == 0 && at % 8 == 0 && at / 8 < kMostSlots ? at / 8 : 0;
}

using Tell = void (*)(const Code&, const uint8_t* at);
inline const char* differs(uint64_t base, Tell tell = nullptr, uint32_t* slot = nullptr) {
    const char* first = nullptr;
    constexpr uint32_t kNone = ~0u;
    uint32_t one = kNone;
    for (const Code& c : kCode) {
        const auto* p = reinterpret_cast<const uint8_t*>(base + c.rva);
        uint64_t h = 0xCBF29CE484222325ull;
        bool good = true;
        for (uint32_t i = c.skip; i < c.size;) {
            uint8_t b[kLoadSize];
            uint32_t n = 1;
            b[0] = p[i];
            for (const Load& l : kLoads) {
                if (l.rva != c.rva + i) continue;
                uint8_t load[kLoadSize];
                loadBytes(load, l.reg);
                const uint32_t s = slotOf(p + i, l.reg);
                if (!s && memcmp(p + i, load, kLoadSize) != 0) break;
                memcpy(b, load, kLoadSize);
                if (one == kNone) one = s;
                good &= s == one;
                n = kLoadSize;
                break;
            }
            for (uint32_t k = 0; k < n; ++k) h = (h ^ b[k]) * 0x100000001B3ull;
            i += n;
        }
        if (good && h == c.sum) continue;
        if (!first) first = c.name;
        if (tell) tell(c, p);
    }
    if (slot) *slot = one == kNone ? 0 : one;
    return first;
}

inline void describe(const Code& c, const uint8_t* at, uint64_t base, void (*line)(const char*)) {
    char t[320];
    const auto bytes = [&t](int n, const uint8_t* p, uint32_t count) {
        for (uint32_t k = 0; k < count && k < 64; ++k) n += snprintf(t + n, sizeof t - n, " %02X", p[k]);
    };
    snprintf(t, sizeof t, "the game's code is not as known: %s (game+0x%X, 0x%X bytes); what stands there:", c.name, c.rva, c.size);
    line(t);
    for (uint32_t i = 0; i < c.size; i += 64) {
        bytes(snprintf(t, sizeof t, "  +%03X", i), at + i, c.size - i);
        line(t);
    }
    for (const Load& l : kLoads) {
        if (l.rva < c.rva || l.rva >= c.rva + c.size) continue;
        const uint32_t i = l.rva - c.rva;
        const uint8_t* to = thunkOf(at + i);
        if (!to) continue;
        const int n = snprintf(t, sizeof t, "  the call at +%03X goes to game%+lld:", i, static_cast<long long>(reinterpret_cast<uint64_t>(to) - base));
        if (runs(to, 32)) bytes(n, to, 32);
        else snprintf(t + n, sizeof t - n, " no code there");
        line(t);
    }
}

inline int64_t ask(Native fn, uint64_t a, uint64_t b, uint64_t c) {
    uint64_t args[4] = {a, b, c, 0}, ret[2] = {};
    Call call{args, ret, 3, 0, {}};
    fn(&call);
    return int64_t(ret[0]);
}

inline Set* find(uint32_t inv, uint32_t pathset) {
    for (Set& e : g.sets)
        if (!e.items.empty() && e.inv == inv && e.pathset == pathset) return &e;
    return nullptr;
}

inline void giveUp() {
    g.failed = true;
    g.s->due = 0;
    g.s->old = 1;
    g.s->one = 0;
}

inline void addUp(Set& e) {
    const double t = g.now();
    uint32_t a = 0, b = 0;
    const auto amount = reinterpret_cast<Native>(g.s->amountOn);
    for (Guid& id : e.items) {
        a += uint32_t(ask(amount, e.inv, reinterpret_cast<uint64_t>(&id), 0));
        b += uint32_t(ask(amount, e.inv, reinterpret_cast<uint64_t>(&id), 1));
    }
    e.moved |= e.sum0 != int32_t(a) || e.sum1 != int32_t(b);
    e.sum0 = int32_t(a);
    e.sum1 = int32_t(b);
    e.sumAt = g.now();
    e.sumCost = e.sumAt - t;
    if (e.sumCost > g.worst) g.worst = e.sumCost;
    ++g.added;
}

constexpr double kFirstAge = 1000, kMostAge = 5000, kMovedAge = 100;
inline double sumAge(const Set& e) { const double d = e.sumCost * 10; return d < 10 ? 10 : d > 100 ? 100 : d; }
inline double listAge(const Set& e) { return e.moved ? kMovedAge : e.age; }

inline bool handOut(Set& e, Call* c) {
    auto* out = reinterpret_cast<uint64_t*>(c->args[3]);
    const uint64_t was = *out;
    const Guid& h = e.items[0];
    uint64_t id[2] = {uint64_t(h.w[0]) << 32 | h.w[1], uint64_t(h.w[2]) << 32 | h.w[3]};
    Ids ids{1, 1, id};
    const auto lock = reinterpret_cast<void*>(g.base + kLock);
    reinterpret_cast<void (*)(void*)>(g.base + kTake)(lock);
    g.make(&ids, out);
    reinterpret_cast<void (*)(void*)>(g.base + kGive)(lock);
    if (!*out || *out == was) return false;
    const auto* arr = reinterpret_cast<const uint8_t*>(*out);
    uint32_t n, stride;
    memcpy(&n, arr + 8, 4);
    memcpy(&stride, arr + 0x10, 4);
    if (n != 1 || stride != sizeof h || memcmp(arr + 0x28, &h, sizeof h) != 0) {
        *out = 0;
        *c->ret = 0;
        return false;
    }
    *c->ret = 1;
    g.s->inv = e.inv;
    g.s->head = h;
    g.s->sum0 = e.sum0;
    g.s->sum1 = e.sum1;
    g.s->thread = GetCurrentThreadId();
    g.dueAt = g.now();
    g.s->due = 1;
    ++g.given;
    return true;
}

inline uint64_t before(Call* c) {
    Turn turn;
    if (!turn.mine) return 0;
    const uint32_t me = GetCurrentThreadId();
    const double t = g.now();
    if (g.s->thread && g.s->thread != me) {
        ++g.otherThread;
        if (g.s->due && t - g.dueAt < 100) { g.askThread = 0; return 0; }
    }
    g.s->due = 0;
    g.askThread = me;
    g.askOut = reinterpret_cast<uint64_t*>(c->args[3]);
    g.was = *g.askOut;
    Set* e = find(uint32_t(c->args[0]), uint32_t(c->args[1]));
    if (!e) return 0;
    if (t - e->sumAt >= sumAge(*e)) addUp(*e);
    if (t - e->listAt >= listAge(*e)) return 0;
    return handOut(*e, c);
}

inline void after(Call* c) {
    Turn turn;
    const uint32_t inv = uint32_t(c->args[0]), pathset = uint32_t(c->args[1]);
    if (!turn.mine || g.askThread != GetCurrentThreadId() || g.askOut != reinterpret_cast<uint64_t*>(c->args[3])) return;
    g.askThread = 0;
    if (pathset == kHomePathset || !uint8_t(*c->ret)) return;
    const uint64_t made = *g.askOut;
    if (!made || made == g.was) return;
    const auto* arr = reinterpret_cast<const uint8_t*>(made);
    uint32_t n, stride;
    memcpy(&n, arr + 8, 4);
    memcpy(&stride, arr + 0x10, 4);
    Set* e = find(inv, pathset);
    if (n <= kNormal) {
        if (e) e->items.clear();
        return;
    }
    if (n > g.longest) g.longest = n;
    if (n > kMost || stride != sizeof(Guid)) return giveUp();
    const bool again = e != nullptr;
    if (!e) e = &g.sets[g.next++ % 4];
    const bool same = again && !e->moved && e->items.size() == n;
    e->inv = inv;
    e->pathset = pathset;
    e->items.resize(n);
    memcpy(e->items.data(), arr + 0x28, size_t(n) * sizeof(Guid));
    e->listAt = g.now();
    addUp(*e);
    e->age = !same ? kFirstAge : e->age * 2 > kMostAge ? kMostAge : e->age * 2;
    e->moved = false;
    ++g.read;
    if (!handOut(*e, c)) return giveUp();
    if (g.first && g.read == 1) g.first(n, e->sumCost);
}

inline void reset() {
    for (Set& e : g.sets) e.items.clear();
    g.next = 0;
    g.longest = g.given = g.read = g.added = 0;
    g.worst = 0;
    g.failed = false;
    g.otherThread = g.askThread = 0;
    g.s->thread = 0;
}

struct Writer {
    uint8_t* p;
    void put(std::initializer_list<uint8_t> b) { for (uint8_t x : b) *p++ = x; }
    void rel(const void* target, int after) {
        const int32_t v = int32_t(static_cast<const uint8_t*>(target) - (p + 4 + after));
        memcpy(p, &v, 4);
        p += 4;
    }
    uint8_t* jcc(uint8_t cc) { *p++ = 0x0F; *p++ = cc; p += 4; return p; }
    uint8_t* jmp() { *p++ = 0xE9; p += 4; return p; }
    void land(uint8_t* from) { const int32_t v = int32_t(p - from); memcpy(from - 4, &v, 4); }
    void isZero(const uint8_t* flag) { put({0x80, 0x3D}); rel(flag, 1); *p++ = 0; }
    void call(const void* at) { put({0xFF, 0x15}); rel(at, 0); }
};

inline size_t emitList(uint8_t* t, Shared* s) {
    Writer w{t};
    w.put({0x53, 0x48, 0x83, 0xEC, 0x20, 0x48, 0x89, 0xCB});
    w.put({0x83, 0x79, 0x10, 0x00});
    uint8_t* a = w.jcc(0x88);
    w.isZero(&s->up);
    uint8_t* b = w.jcc(0x84);
    w.put({0x48, 0x8B, 0x01, 0x81, 0x78, 0x10});
    memcpy(w.p, &kCashItem, 4); w.p += 4;
    uint8_t* c = w.jcc(0x85);
    w.isZero(&s->one);
    uint8_t* d = w.jcc(0x84);
    w.call(&s->before);
    w.put({0x48, 0x85, 0xC0});
    uint8_t* e = w.jcc(0x85);
    w.put({0x48, 0x89, 0xD9});
    w.isZero(&s->one);
    uint8_t* f = w.jcc(0x84);
    w.call(&s->listOn);
    w.isZero(&s->one);
    uint8_t* g1 = w.jcc(0x84);
    w.put({0x48, 0x89, 0xD9});
    w.call(&s->after);
    uint8_t* h = w.jmp();
    w.land(d); w.land(f);
    w.isZero(&s->old);
    uint8_t* i = w.jcc(0x85);
    w.call(&s->listOn);
    w.put({0x48, 0x8B, 0x43, 0x08, 0x80, 0x38, 0x00});
    uint8_t* j = w.jcc(0x84);
    w.put({0x48, 0x8B, 0x03, 0x48, 0x8B, 0x40, 0x18});
    w.put({0x48, 0x8B, 0x00, 0x48, 0x85, 0xC0});
    uint8_t* k = w.jcc(0x84);
    w.put({0x83, 0x78, 0x08, uint8_t(kNormal)});
    uint8_t* l = w.jcc(0x86);
    w.put({0xC6, 0x05}); w.rel(&s->old, 1); *w.p++ = 1;
    uint8_t* m = w.jmp();
    w.land(i);
    w.put({0x48, 0x8B, 0x43, 0x08, 0x48, 0x83, 0x20, 0x00});
    w.put({0xFF, 0x05}); w.rel(&s->skipped, 0);
    uint8_t* n = w.jmp();
    w.land(a); w.land(b); w.land(c);
    w.call(&s->listOn);
    for (uint8_t* x : {e, g1, h, j, k, l, m, n}) w.land(x);
    w.put({0x48, 0x83, 0xC4, 0x20, 0x5B, 0xC3});
    return size_t(w.p - t);
}

inline size_t emitAmount(uint8_t* t, Shared* s) {
    Writer w{t};
    w.isZero(&s->due);
    uint8_t* a = w.jcc(0x84);
    w.put({0x83, 0x79, 0x10, 0x00});
    uint8_t* b = w.jcc(0x88);
    w.put({0x65, 0x8B, 0x14, 0x25, 0x48, 0x00, 0x00, 0x00});
    w.put({0x3B, 0x15}); w.rel(&s->thread, 0);
    uint8_t* t2 = w.jcc(0x85);
    w.put({0x48, 0x8B, 0x01, 0x8B, 0x10, 0x3B, 0x15}); w.rel(&s->inv, 0);
    uint8_t* c = w.jcc(0x85);
    w.put({0x48, 0x8B, 0x50, 0x08, 0x48, 0x85, 0xD2});
    uint8_t* d = w.jcc(0x84);
    w.put({0x4C, 0x8B, 0x02, 0x4C, 0x3B, 0x05}); w.rel(&s->head.w[0], 0);
    uint8_t* e = w.jcc(0x85);
    w.put({0x4C, 0x8B, 0x42, 0x08, 0x4C, 0x3B, 0x05}); w.rel(&s->head.w[2], 0);
    uint8_t* f = w.jcc(0x85);
    w.put({0xC6, 0x05}); w.rel(&s->due, 1); *w.p++ = 0;
    w.put({0x4C, 0x8B, 0x05}); w.rel(&s->sum1, 0);
    w.put({0x83, 0x78, 0x10, 0x00});
    w.put({0x4C, 0x0F, 0x44, 0x05}); w.rel(&s->sum0, 0);
    w.put({0x48, 0x8B, 0x41, 0x08, 0x4C, 0x89, 0x00, 0xC3});
    for (uint8_t* x : {a, b, t2, c, d, e, f}) w.land(x);
    w.put({0xFF, 0x25}); w.rel(&s->amountOn, 0);
    return size_t(w.p - t);
}
}
