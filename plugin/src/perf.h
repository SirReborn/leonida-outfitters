// Wardrobe Studio: the performance monitor, the part every timed place needs. All rights reserved.

#pragma once
#include <windows.h>
#include <intrin.h>

#include <atomic>
#include <cstdint>
#include <utility>

namespace perf {
enum Kind : uint8_t {
    kTick,
    kStep,
    kHook,
    kPage,
    kFiber,
};

#define PERF_PLACES(X) \
    X(OwnedTick,      kTick,  0, "owned pieces index: every frame") \
    X(Payout,         kTick,  0, "payout check") \
    X(UnlockRepair,   kTick,  0, "unlock repair") \
    X(Ui,             kTick,  0, "our messages and the black fade") \
    X(Shop,           kTick,  0, "wardrobe page: every frame") \
    X(PagePieces,     kTick,  0, "the game's own clothes on our page") \
    X(PauseRow,       kTick,  0, "pause menu row") \
    X(ChoiceBox,      kTick,  0, "choice box") \
    X(Salon,          kTick,  0, "salon page: every frame") \
    X(Tattoo,         kTick,  0, "tattoo page: every frame") \
    X(TattooStudio,   kTick,  0, "tattoo page of a real studio") \
    X(RealSalon,      kTick,  0, "salon page of a real salon") \
    X(Studio,         kTick,  0, "way to the room and back") \
    X(Vault,          kTick,  0, "watches in the vault: the prompt") \
    X(Phone,          kTick,  0, "phone calls held") \
    X(StoreStaff,     kTick,  0, "staff of our store") \
    X(StaffFiber,     kFiber, 0, "staff of our store: making one") \
    X(StoreCars,      kFiber, 0, "vehicles of our store") \
    X(Room,           kTick,  0, "white room: light and rest") \
    X(RoomAhead,      kTick,  0, "white room: when to make it ahead") \
    X(Vest,           kTick,  0, "vest") \
    X(TakeOff,        kTick,  0, "take off, helmets, saved outfits") \
    X(WheelKeep,      kTick,  0, "owned goggles and hard hats stay on the wheel") \
    X(WornKits,       kTick,  0, "worn pieces: log") \
    X(ListPace,       kTick,  0, "pace of the wardrobe list") \
    X(WardrobeOpen,   kTick,  0, "a wardrobe opens: worn is owned") \
    X(ViewFix,        kTick,  0, "thigh and body hair view") \
    X(RingView,       kTick,  0, "ring camera") \
    X(BodyHide,       kTick,  0, "body parts under mannequin pieces") \
    X(Lashes,         kTick,  0, "Jason's own brows and lashes: who is played") \
    X(SalonWords,     kTick,  0, "the words of a salon's prompt: who is played") \
    X(WearAny,        kTick,  0, "wear anything: switch") \
    X(NoFill,         kTick,  0, "no filler clothes") \
    X(Holster,        kTick,  0, "pistol in the shoulder holster") \
    X(ClothesWheel,   kTick,  0, "clothes on the gear wheel") \
    X(AutoAdd,        kTick,  0, "list of our pieces: owned or not") \
    X(SlotMove,       kTick,  0, "salon pieces: right slot") \
    X(UpdateCheck,    kTick,  0, "message that a newer version is out") \
    X(Load,           kStep,  0, "start: settings and lists") \
    X(PageStep,       kStep,  0, "wardrobe page: our step in the game's script") \
    X(GuestStep,      kStep,  0, "salon / tattoo page: our step in the game's script") \
    X(PageLook,       kStep,  4, "salon / tattoo page: is it our turn") \
    X(ScanHeaps,      kStep,  0, "search of the whole script memory (scanHeaps)") \
    X(ScanNatives,    kStep,  0, "search for the game's natives") \
    X(ScanScripts,    kStep,  0, "search for a loaded script") \
    X(PagePreload,    kPage,  0, "game page: preload") \
    X(PageOpen,       kPage,  0, "game page: open") \
    X(PageTick,       kPage,  0, "game page: its own tick") \
    X(PageCall,       kPage,  0, "game page: other script calls") \
    X(OwnedBuild,     kStep,  0, "owned pieces index: search and build") \
    X(UiFrame,        kStep,  0, "our picture handed to UiKit") \
    X(OtherPlugins,   kStep,  0, "our other plugins (listed below)") \
    X(LogLine,        kStep,  0, "lines written to ViceHook.log") \
    X(StoreSave,      kStep,  0, "way back written to disk") \
    X(RoomPlan,       kStep,  0, "white room: plan and check") \
    X(RoomProp,       kFiber, 0, "white room: one prop") \
    X(RoomHelper,     kFiber, 0, "white room: helpers") \
    X(Worker,         kFiber, 0, "worker: moves, room, visits") \
    X(EarlyThread,    kFiber, 0, "start threads (vest, eye looks)") \
    X(Keys,           kStep,  0, "key presses") \
    X(HookCarrier,    kHook,  4, "hook: PLAYER_PED_ID / DOES_ENTITY_EXIST (page only)") \
    X(HookCashBefore, kHook,  4, "hook: cash list, before (page only)") \
    X(HookCashAfter,  kHook,  4, "hook: cash list, after (page only)") \
    X(HookKitStyles,  kHook,  0, "hook: wear style list") \
    X(HookWornStyle,  kHook,  0, "hook: worn wear style") \
    X(HookKeyState,   kHook,  4, "hook: GetAsyncKeyState (page only)") \
    X(HookBodyKits,   kHook,  0, "hook: kits of an outfit") \
    X(HookLookFill,   kHook,  0, "hook: look fill") \
    X(HookWearAny,    kHook,  2, "hook: wear anything, what a piece takes off") \
    X(HookGetItem,    kHook,  3, "hook: inventory item info") \
    X(HookPageSend,   kHook,  2, "hook: page messages (tattoo page)") \
    X(HookLabel,      kHook,  5, "hook: text lookup (tattoo page)") \
    X(HookCopySet,    kHook,  0, "hook: look copied (tattoo page)") \
    X(HookKinds,      kHook,  0, "hook: kinds of a kit (tattoo page)") \
    X(HookCopyWorn,   kHook,  0, "hook: worn clothes copied") \
    X(HookVestOff,    kHook,  0, "hook: vest off at 0 armour") \
    X(HookEyeLooks,   kHook,  0, "hook: eye look table, once at the start") \
    X(HookWornPieces, kHook,  3, "hook: worn pieces for the page") \
    X(HookWardrobe,   kHook,  3, "hook: ped flag, a wardrobe opens") \
    X(HookLashes,     kHook,  0, "hook: Lucia's lashes on Jason") \
    X(HookHolster,    kHook,  2, "hook: is a put-away gun seen") \
    X(HookSalonWords, kHook,  0, "hook: the words of a salon's prompt") \
    X(HookRingInfo,   kHook,  3, "hook: item info for the ring camera") \
    X(HookBone,       kHook,  6, "hook: bone check") \
    X(HookChild,      kHook,  6, "hook: piece in a slot, short list") \
    X(HookParent,     kHook,  6, "hook: piece of a parent, short list") \
    X(HookRoom,       kHook,  6, "hook: room in a slot, short list") \
    X(Monitor,        kStep,  0, "this monitor itself")

enum Place : uint16_t {
#define PERF_X(id, kind, shift, name) k##id,
    PERF_PLACES(PERF_X)
#undef PERF_X
    kPlaces
};
struct PlaceAbout { Kind kind; uint8_t shift; const char* name; };
inline constexpr PlaceAbout kAbout[kPlaces] = {
#define PERF_X(id, kind, shift, name) {kind, shift, name},
    PERF_PLACES(PERF_X)
#undef PERF_X
};

inline std::atomic<bool> g_on{false};

struct Cell {
    std::atomic<uint64_t> n{0}, self{0}, all{0}, worst{0};
};
struct Entry {
    uint64_t base, sp, mark, self, all, paid;
    const void* scope;
    uint16_t place;
};
constexpr int kBlocks = 96, kDeep = 12;
#pragma warning(push)
#pragma warning(disable : 4324)
struct alignas(64) Block {
    Cell cell[kPlaces];
    std::atomic<uint64_t> self{0};
    std::atomic<uint64_t> calls{0};
    std::atomic<uint32_t> thread{0};
    int deep = 0;
    uint8_t turn[kPlaces] = {};
    Entry open[kDeep] = {};
};
#pragma warning(pop)
inline Block g_block[kBlocks];
inline std::atomic<int> g_blocks{0};
inline std::atomic<uint64_t> g_late[kPlaces];
inline thread_local Block* t_block = nullptr;

inline uint64_t ticks() { return __rdtsc(); }
template <class T> inline void addOwn(std::atomic<T>& a, T v) { a.store(a.load(std::memory_order_relaxed) + v, std::memory_order_relaxed); }

__declspec(noinline) inline Block* mine() {
    if (!t_block) {
        if (g_blocks.load(std::memory_order_relaxed) >= kBlocks) return nullptr;
        const int i = g_blocks.fetch_add(1);
        if (i >= kBlocks) { g_blocks.store(kBlocks); return nullptr; }
        t_block = &g_block[i];
        t_block->thread.store(GetCurrentThreadId(), std::memory_order_relaxed);
    }
    return t_block;
}
inline void charge(Block& b, uint64_t now) {
    if (!b.deep) return;
    Entry& e = b.open[b.deep - 1];
    if (now > e.mark) e.self += now - e.mark;
    e.mark = now;
}
inline void pay(Block& b, Entry& e) {
    const uint64_t self = (e.self - e.paid) << kAbout[e.place].shift;
    e.paid = e.self;
    addOwn(b.cell[e.place].self, self);
    addOwn(b.self, self);
}
inline void closeTop(Block& b, uint64_t now) {
    charge(b, now);
    Entry& e = b.open[--b.deep];
    pay(b, e);
    Cell& c = b.cell[e.place];
    const uint64_t all = e.self + e.all;
    addOwn(c.all, all << kAbout[e.place].shift);
    if (all > c.worst.load(std::memory_order_relaxed)) c.worst.store(all, std::memory_order_relaxed);
    if (b.deep) b.open[b.deep - 1].all += all, b.open[b.deep - 1].mark = now;
}

inline void dropDead(Block& b, uint64_t base, uint64_t sp, uint64_t now) {
    while (b.deep && b.open[b.deep - 1].base == base && b.open[b.deep - 1].sp < sp) closeTop(b, now);
}

__declspec(noinline) inline bool enter(Place place, const void* scope) {
    Block* b = mine();
    if (!b) { g_late[place].fetch_add(1, std::memory_order_relaxed); return false; }
    addOwn(b->cell[place].n, uint64_t(1));
    addOwn(b->calls, uint64_t(1));
    if (const uint8_t shift = kAbout[place].shift; shift && (b->turn[place]++ & ((1u << shift) - 1))) return false;
    const uint64_t base = __readgsqword(0x08), sp = reinterpret_cast<uint64_t>(_AddressOfReturnAddress()), now = ticks();
    dropDead(*b, base, sp, now);
    if (b->deep >= kDeep) return false;
    charge(*b, now);
    b->open[b->deep++] = Entry{base, sp, now, 0, 0, 0, scope, place};
    return true;
}
__declspec(noinline) inline void leave(const void* scope) {
    Block* b = t_block;
    if (!b) return;
    int at = b->deep - 1;
    while (at >= 0 && b->open[at].scope != scope) --at;
    if (at < 0) return;
    const uint64_t now = ticks();
    while (b->deep > at) closeTop(*b, now);
}

struct Scope {
    bool in;
    explicit Scope(Place place) : in(g_on.load(std::memory_order_relaxed) && enter(place, this)) {}
    ~Scope() { if (in) leave(this); }
    Scope(const Scope&) = delete;
    Scope& operator=(const Scope&) = delete;
};

struct Kept { Entry e[2]; int n = 0; };
__declspec(noinline) inline void lift(Place place, Kept& kept) {
    Block* b = t_block;
    if (!b || !b->deep) return;
    const uint64_t base = __readgsqword(0x08), now = ticks();
    charge(*b, now);
    const auto top = [&] { return b->deep && b->open[b->deep - 1].base == base ? &b->open[b->deep - 1] : nullptr; };
    if (const Entry* e = top(); e && e->place == place) {
        kept.e[kept.n++] = *e, --b->deep;
        if (const Entry* hook = top(); hook && kAbout[place].kind != kHook && kAbout[hook->place].kind == kHook) kept.e[kept.n++] = *hook, --b->deep;
    }
    if (b->deep) b->open[b->deep - 1].mark = now;
}
__declspec(noinline) inline void putBack(Kept& kept) {
    Block* b = mine();
    if (!b) return;
    const uint64_t now = ticks();
    dropDead(*b, kept.e[0].base, kept.e[0].sp, now);
    charge(*b, now);
    while (kept.n && b->deep < kDeep) kept.e[--kept.n].mark = now, b->open[b->deep++] = kept.e[kept.n];
}
struct Lifted {
    Kept kept;
    explicit Lifted(Place place) { if (g_on.load(std::memory_order_relaxed)) lift(place, kept); }
    ~Lifted() { if (kept.n) putBack(kept); }
};
template <class F, class... A>
__forceinline decltype(auto) gameTimed(Place place, F fn, A... a) {
    Lifted l(place);
    return fn(a...);
}

template <class F, class... A>
__declspec(noinline) decltype(auto) game(Place place, F fn, A... a) { return gameTimed(place, fn, a...); }

template <Place P, auto Fn> struct Hooked;
template <Place P, class R, class... A, R (*Fn)(A...)>
struct Hooked<P, Fn> {
    static R call(A... a) {
        if (!g_on.load(std::memory_order_relaxed)) return Fn(a...);
        Scope s(P);
        return Fn(a...);
    }
};
template <Place P, auto Fn> inline constexpr auto hooked = &Hooked<P, Fn>::call;

struct Parked { Entry open[kDeep]; int n = 0; };
__declspec(noinline) inline void park(Parked& p) {
    Block* b = t_block;
    if (!b || !b->deep) return;
    const uint64_t base = __readgsqword(0x08), now = ticks();
    charge(*b, now);
    int from = b->deep;
    while (from && b->open[from - 1].base == base) --from;
    for (int i = from; i < b->deep; ++i) pay(*b, b->open[i]), p.open[p.n++] = b->open[i];
    b->deep = from;
    if (b->deep) b->open[b->deep - 1].mark = now;
}
__declspec(noinline) inline void unpark(Parked& p) {
    if (!p.n) return;
    Block* b = mine();
    if (!b) return;
    const uint64_t now = ticks();
    charge(*b, now);
    for (int i = 0; i < p.n && b->deep < kDeep; ++i) b->open[b->deep++] = p.open[i];
    if (b->deep) b->open[b->deep - 1].mark = now;
}
inline void* g_mainFiber = nullptr;
inline void (*g_woken)(bool shortWait) = nullptr;
template <class F>
__declspec(noinline) void waitTimed(bool shortWait, F wait) {
    Parked p;
    park(p);
    wait();
    unpark(p);
    if (g_woken && GetCurrentFiber() == g_mainFiber) g_woken(shortWait);
}
template <class F>
inline void waiting(bool shortWait, F wait) {
    if (g_on.load(std::memory_order_relaxed)) waitTimed(shortWait, wait);
    else wait();
}

inline Block* payOpen() {
    Block* b = mine();
    if (!b) return nullptr;
    charge(*b, ticks());
    for (int i = 0; i < b->deep; ++i) pay(*b, b->open[i]);
    return b;
}

void load();
void onKey(DWORD key, bool down);

inline std::atomic<bool> g_leaveOut{false};
inline bool optional() { return !g_leaveOut.load(std::memory_order_relaxed); }
}

namespace perf {
inline void wait(DWORD ms) {
    { Scope s(kUiFrame); uiFrame(); }
    scriptWait(ms);
}
}
#ifdef WAIT
#undef WAIT
#endif
#define WAIT(ms) perf::waiting((ms) == 0, [&] { perf::wait(ms); })
#define PERF_TICK(place, call) do { perf::Scope perfScope(perf::place); call; } while (0)
