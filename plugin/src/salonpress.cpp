// Wardrobe Studio: what the salon page does with a press on a brow, lash, body hair, make-up, brow color or contacts tile, for the log. All rights reserved.

#include "salonpress.h"

#include <algorithm>
#include <atomic>
#include <cstring>

#include "paints.h"
#include "takeoff.h"
#include "tattooclear.h"

namespace salonpress {
namespace {
#include "salonslots.inc"
constexpr uint64_t INV_ID_FROM_PED = 0x5C09919CEC2DCB5Dull, INV_FIND_GUID_AT_SLOT = 0x1CBF7518D855D957ull, INV_GUID_FROM_ITEMID = 0xE7A37576779202C1ull,
                   INV_GET_ITEM = 0x3B546F7668FF1710ull;
constexpr uint64_t kPageType = 0xBAA9445A745EAA01ull;
constexpr uint32_t kAccept[] = {0xC7B5340Au, 0x43DBF61Fu, 0x5734A944u};
constexpr uint32_t kBusy = 7, kWear = 1, kKnown = 8, kSelect = 8;
constexpr uint64_t kWatch = 3500, kMessagesBefore = 300, kMessagesAfter = 600;
constexpr int kMostPresses = 40;
constexpr int kGoodMessages = 3;

struct alignas(16) Guid { uint64_t a = 0, b = 0; };
struct Page { bool found = false; uint32_t flags = 0, last = 0, timer = 0, shown = 0, enabled = 0; };
struct Marks { int now = -1, before = -1, seen = -1; };
struct Message { uint64_t at; uint32_t app, m[3]; };

constexpr uint32_t kRing = 32;
Message g_ring[kRing];
std::atomic<uint32_t> g_count{0};
void onMessage(uint32_t app, const uint32_t* m) {
    Message e{ws::now(), app, {}};
    __try { memcpy(e.m, m, sizeof e.m); } __except (EXCEPTION_EXECUTE_HANDLER) { return; }
    const uint32_t n = g_count.load(std::memory_order_relaxed);
    g_ring[n % kRing] = e;
    g_count.store(n + 1, std::memory_order_release);
}

bool g_up = false, g_listens = false, g_toldPage = false, g_toldPaints = false;
constexpr uint32_t kFreckles = 0x268D8A77u;
int g_presses = 0, g_goodTold = 0;
uint64_t g_itemSince = 0;
const char* g_way = "";
Page g_was;
uint32_t g_wasItem = 0;
struct Watch { uint32_t item = 0; int kind = 0; uint64_t at = 0, onAt = 0, offAt = 0; Page before; Marks marks; bool on = false, ordered = false, bought = false; int again = 0; } g_w;

Page readPage(const pagecall::Found& f) {
    Page p;
    const uint64_t c = pagecall::object(f), menu = c ? pagecall::f64(c + 0x78) : 0;
    if (!menu) return p;
    uint64_t o = pagecall::f64(menu + 0x48);
    for (uint32_t at = 0x10; pagecall::typeHash(o) != kPageType && at <= 0xF8; at += 8) o = pagecall::f64(menu + at);
    if (pagecall::typeHash(o) != kPageType) return p;
    p.found = true;
    p.flags = pagecall::f32(o + 0xAC);
    p.last = pagecall::f32(o + 0xA4);
    p.timer = pagecall::f32(o + 0x9C);
    if (const uint64_t d = pagecall::f64(o + 8)) p.shown = pagecall::f32(d + 0xC), p.enabled = pagecall::f32(d + 0x10);
    return p;
}
int markIn(int32_t inv, const Guid& parent, uint32_t item, uint32_t slot) {
    Guid in = parent, out;
    if (!vh::invoke<bool>(INV_GUID_FROM_ITEMID, (uint64_t)(int64_t)inv, reinterpret_cast<uint64_t>(&in), (uint64_t)item, (uint64_t)slot, reinterpret_cast<uint64_t>(&out)) || !(out.a || out.b)) return -1;
    alignas(16) uint8_t data[0x80] = {};
    if (!vh::invoke<bool>(INV_GET_ITEM, (uint64_t)(int64_t)inv, reinterpret_cast<uint64_t>(&out), reinterpret_cast<uint64_t>(data), (uint64_t)0)) return -1;
    return data[0x28] ? 1 : 0;
}
Marks readMarks(const Ped& me, uint32_t item, int kind) {
    Marks m;
    const int32_t inv = vh::invoke<int32_t>(INV_ID_FROM_PED, me);
    Guid parent;
    if (inv == -1 || inv == 0 || !vh::invoke<bool>(INV_FIND_GUID_AT_SLOT, (uint64_t)(int64_t)inv, (uint64_t)4, reinterpret_cast<uint64_t>(&parent)) || !(parent.a || parent.b)) return m;
    const auto before = [&] { return kKinds[kind].before ? markIn(inv, parent, item, kKinds[kind].before) : -1; };
    m.seen = std::max(markIn(inv, parent, item, kKinds[kind].slot), before());
    takeoff::trueMarks(true);
    m.now = markIn(inv, parent, item, kKinds[kind].slot);
    m.before = before();
    takeoff::trueMarks(false);
    return m;
}
uint32_t onBody(const Ped& p, int kind) {
    if (!ws::exists(p)) return 0;
    static unsigned worn[512];
    const int n = takeoff::wornKits(p, worn, 512);
    for (int i = 0; i < n; ++i)
        for (const Item& k : kItems) if (k.kind == kind && k.id == worn[i]) return k.id;
    return 0;
}
const char* word(int mark) { return mark < 0 ? "not there" : mark ? "MARKED WORN" : "owned"; }
bool owned(const Marks& m) { return m.now >= 0 || m.before >= 0; }

const char* reason() {
    if (g_w.before.found && (g_w.before.flags & kBusy)) return "the page was still busy with something else and drops every press";
    if (g_w.marks.seen == 1) return g_w.marks.now == 1 || g_w.marks.before == 1 ? "the inventory has it marked as worn, the page has nothing to do" : "the page is told it is worn, the inventory does not say so";
    if (g_w.onAt) return "it went on and was taken off again";
    if (g_w.ordered) return "the page ordered it, the body never got it";
    if (!g_w.before.found) return "the page could not be read";
    if ((g_w.before.flags & kKnown) && g_w.before.last == g_w.item) return "the page takes it for the piece pressed last";
    if (!(g_w.before.shown & g_w.before.enabled & kSelect)) return "owned and not worn: the page has no action for such a tile";
    return "the page did nothing";
}
void messages() {
    if (!g_listens) return ws::log("salon press:   the screen's messages could not be listened to");
    std::string s;
    const uint32_t n = g_count.load(std::memory_order_acquire);
    int told = 0;
    for (uint32_t i = n > kRing ? n - kRing : 0; i < n && told < 8; ++i) {
        const Message& e = g_ring[i % kRing];
        if (e.at + kMessagesBefore < g_w.at || e.at > g_w.at + kMessagesAfter) continue;
        s += ws::fmt(" [%+d ms app %08X: %08X %d %08X]", int(int64_t(e.at) - int64_t(g_w.at)), e.app, e.m[0], int(e.m[1]), e.m[2]);
        ++told;
    }
    ws::log("salon press:   messages from the screen:%s", told ? s.c_str() : " none, the press did not reach the page");
}
void close(const Ped& me, const Page& now, const char* early) {
    if (!g_w.item) return;
    const uint32_t body = onBody(me, g_w.kind);
    const Marks m = readMarks(me, g_w.item, g_w.kind);
    const bool on = body == g_w.item;
    std::string how;
    if (on) how = g_w.on ? "it was on already" : ws::fmt("it is on, after %d ms", int(g_w.onAt - g_w.at));
    else if (early) how = std::string("not on, but only looked at for a moment: ") + early;
    else if (g_w.on) how = "it was on and came off";
    else if (!owned(g_w.marks)) how = owned(m) ? "bought, but NOT ON" : "not bought";
    else how = std::string("REFUSED: ") + reason();
    ws::log("salon press: %s %08X: %s. Now: %s %08X on, own slot %s, old slot %s, page flags %X, last %08X, timer %u%s%s%s", kKinds[g_w.kind].name, g_w.item, how.c_str(), kKinds[g_w.kind].name, body,
            word(m.now), word(m.before), now.flags, now.last, now.timer, g_w.ordered ? ", wear seen" : "", g_w.bought ? ", purchase seen" : "", g_w.offAt ? ws::fmt(", came off after %d ms", int(g_w.offAt - g_w.at)).c_str() : "");
    if (g_w.again) ws::log("salon press:   pressed %d more times meanwhile", g_w.again);
    if (!on && !early) messages();
    else if (on && g_w.bought && g_goodTold++ < kGoodMessages) messages();
    g_w = {};
}
bool pressed() {
    bool accept = false;
    for (const uint32_t a : kAccept) accept = accept || PAD::IS_CONTROL_JUST_PRESSED(0, a) || PAD::IS_CONTROL_JUST_PRESSED(2, a);
    static bool was = false;
    const bool mouse = (GetAsyncKeyState(VK_LBUTTON) & 0x8000) != 0, down = mouse || (GetAsyncKeyState(VK_RETURN) & 0x8000), edge = down && !was;
    was = down;
    if (accept || edge) g_way = accept ? (mouse ? "Select, with the mouse" : "Select") : mouse ? "a left click only: may be a turn of the view or beside the tile" : "Enter only";
    return accept || edge;
}
}

void tick(const pagecall::Found& page, bool stands, const Ped& me, const Ped& copy, uint32_t item, uint32_t cls) {
    if (!stands || !ws::exists(me)) return end();
    const uint64_t t = ws::now();
    if (!g_up) {
        g_up = true;
        g_presses = g_goodTold = 0;
        g_toldPage = false;
        g_was = {};
        g_wasItem = 0;
        g_count = 0;
        g_listens = tattooclear::listen(&onMessage);
    }
    const Page now = readPage(page);
    if (!now.found && !g_toldPage) g_toldPage = true, ws::log("salon press: the page's object was not found, its flags are not in the log");
    int kind = -1;
    for (int k = 0; k < int(sizeof kKinds / sizeof kKinds[0]); ++k) if (cls == kKinds[k].cls) kind = k;
    if (cls == kFreckles && !g_toldPaints) {
        g_toldPaints = true;
        const paints::Look l = paints::look(reinterpret_cast<uint64_t>(getGameBase()));
        ws::log("freckles: %d of %d paints of ours are in the game's list of %d%s", l.ours, paints::kAll, l.all, l.ours == paints::kAll ? "" : ": the tiles without one PAINT NOTHING (is decoration_presets_wardrobe000.zmt in the pack?)");
    }
    const bool started = now.found && g_was.found && (now.flags & ~g_was.flags & (1 | 4)) != 0;
    const bool press = pressed();
    if (item != g_wasItem) g_itemSince = t;
    if (kind >= 0 && item && item == g_wasItem && (press || started)) {
        if (g_w.item == item) {
            if (press && t - g_w.at > 100) ++g_w.again;
        } else if (g_presses < kMostPresses) {
            close(me, now, "another tile was pressed");
            ++g_presses;
            g_w = {};
            g_w.item = item;
            g_w.kind = kind;
            g_w.at = t;
            g_w.before = g_was;
            g_w.marks = readMarks(me, item, kind);
            const uint32_t body = onBody(me, kind);
            g_w.on = body == item;
            ws::log("salon press: %s %08X (class %08X)%s: own slot %s, old slot %s, the page is told %s; %s on the body %08X, on the copy %08X; page flags %X, last %08X, timer %u, buttons shown %X enabled %X; %s, tile looked at for %d ms",
                    kKinds[kind].name, item, cls, press ? "" : ", seen by the page's own flags", word(g_w.marks.now), word(g_w.marks.before), word(g_w.marks.seen), kKinds[kind].name, body, onBody(copy, kind),
                    g_w.before.flags, g_w.before.last, g_w.before.timer, g_w.before.shown, g_w.before.enabled, press ? g_way : "no button seen", int(t - g_itemSince));
        }
    }
    if (g_w.item) {
        g_w.ordered |= now.found && !(g_w.before.flags & kWear) && (now.flags & kWear);
        g_w.bought |= now.found && !(g_w.before.flags & 4) && (now.flags & 4);
        const bool on = onBody(me, g_w.kind) == g_w.item;
        if (on && !g_w.onAt) g_w.onAt = t;
        if (!on && g_w.onAt && !g_w.offAt) g_w.offAt = t;
        if (on) g_w.offAt = 0;
        if (t - g_w.at >= kWatch) close(me, now, nullptr);
    }
    g_was = now;
    g_wasItem = item;
}

void end() {
    if (!g_up) return;
    g_up = false;
    const Ped me = ws::me();
    if (ws::exists(me)) close(me, g_was, "the page closed");
    g_w = {};
    if (g_listens) tattooclear::listen(nullptr);
    g_listens = false;
}
}
