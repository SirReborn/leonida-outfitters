// Wardrobe Studio: a new tattoo takes off the worn ones it covers (tattoooverlap.inc). All rights reserved.
#include "tattooreplace.h"

#include <algorithm>
#include <cstring>
#include <mutex>
#include <string>
#include <vector>

#include "config.h"
#include "tattoohide.h"
#include "tattooclear.h"

namespace tattooreplace {
namespace {
#include "tattoooverlap.inc"

constexpr uint32_t kFnOwned = 0x605414  , kFnRemove = 0x604D72  ,
                   kFnUnwear = 0x606363  ,
                   kFnReady = 0x7E6FDE  , kFnDropReady = 0x5E2A81  ;
constexpr uint64_t kOwner = 0x038FA463B2307109ull, kOwner2 = 0x7B3115A08EE7C802ull, kServices = 0x2EE50BAC171564EFull, kItems = 0x0A72FDD31C2E680Cull;
constexpr uint64_t kScene = 0x88EACB4B30C9799Full, kBody = 0x79607531A2CA289Cull, kPreview = 0xFCEB10D8DA21AB24ull;
constexpr uint64_t kWearing = 0xB9548C32BD16DC09ull  , kLabel = 0x23129158651A9EF0ull  ;
constexpr uint32_t kTextRva = 0x375D280;

constexpr uint32_t kNameKinds[] = {0x73186832u  , 0x1E32A1BBu, 0x00DCA6E6u  };
constexpr uint64_t kKeepMs = 10000  , kWearMs = 6000, kGoneMs = 5000;
constexpr int kPollSteps = 6, kMostMisses = 100  ;
constexpr size_t kMostWatched = 12;

struct Watch { uint32_t item; uint64_t seen; int owned = -1; uint64_t bought = 0; };
struct Victim { uint32_t item; int state = 0; bool owned = false; uint64_t at = 0; };
std::mutex g_lock;
std::vector<Watch> g_watch;
std::vector<Victim> g_victims;
int g_poll = 0, g_misses = 0;
std::string g_missed;
bool g_off = false, g_found = false;
bool g_all = false;
uint64_t g_took = 0;
constexpr uint64_t kAllGapMs = 500;
bool g_stale = false;

int place(uint32_t item) {
    const auto p = std::lower_bound(std::begin(kIds), std::end(kIds), item);
    return p != std::end(kIds) && *p == item ? int(p - kIds) : -1;
}
std::vector<uint32_t> row(uint32_t item) {
    std::vector<uint32_t> r;
    const int me = place(item);
    const uint8_t* p = kPairs;
    const auto next = [&] {
        uint32_t v = 0;
        for (int s = 0;; s += 7) {
            const uint8_t b = *p++;
            v |= uint32_t(b & 127) << s;
            if (b < 128) return v;
        }
    };
    for (int i = 0; me >= 0 && i <= me; ++i) {
        int j = i;
        for (uint32_t n = next(); n; --n) {
            j += int(next()) + 1;
            if (i == me) r.push_back(kIds[j]);
            else if (j == me) r.push_back(kIds[i]);
        }
    }
    return r;
}
bool worn(uint32_t item) {
    const Ped p = ws::me();
    return ws::exists(p) && vh::invoke<bool>(kWearing, p, item);
}
const char* text(uint32_t label) {
    const uint64_t base = reinterpret_cast<uint64_t>(getGameBase());
    if (!base || !label) return nullptr;
    uint64_t any = 0;
    __try {
        const char* t = reinterpret_cast<const char* (*)(uint64_t*, uint32_t, bool)>(base + kTextRva)(&any, label, true);
        return t && *t ? t : nullptr;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return nullptr; }
}
std::string name(uint32_t item) {
    for (const uint32_t kind : kNameKinds)
        if (const char* t = text(vh::invoke<uint32_t>(kLabel, item, kind, 0u, 0u))) return t;
    return "";
}
void off(const char* why, bool callFailed = true) {
    if (!g_off) ws::log("tattoo replace: %s: nothing more is taken off in this visit", why);
    g_off = true;
    if (callFailed) tattoohide::stop("a script call failed");
}

uint64_t find(const pagecall::Found& page, std::string* why, uint64_t wanted) {
    using pagecall::f64;
    const auto no = [&](const std::string& s) { if (why) *why = s; return uint64_t(0); };
    const auto t = [](uint64_t o) { return (unsigned long long)pagecall::typeHash(o); };
    const uint64_t c = pagecall::object(page), who = c ? f64(c + 0x138) : 0, type = pagecall::typeHash(who);
    if (type != kOwner && type != kOwner2) return no(ws::fmt("page +138 is %s, type %llX", who ? "not an inventory" : "empty", (unsigned long long)type));
    const uint64_t all = f64(who + 0x20), list = pagecall::typeHash(all) == kServices ? f64(all + 0x10) : 0;
    if (!list) return no(ws::fmt("inventory %llX +20 is %s, type %llX", (unsigned long long)type, all ? "not the service list" : "empty", t(all)));
    const uint32_t size = pagecall::f32(list + 0x10), room = pagecall::f32(list + 8), count = pagecall::f32(all + 0x18), n = std::min({count, room, 256u});
    if (size < 0x18 || size > 0x40 || (size & 7)) return no(ws::fmt("the service list has entries of %u bytes, %u of %u", size, count, room));
    std::string seen;
    for (uint32_t i = 0; i < n; ++i) {
        const uint64_t s = f64(list + 0x28 + uint64_t(size) * i + 0x10);
        if (!s) continue;
        if (pagecall::typeHash(s) != wanted) { if (i < 24) seen += ws::fmt(" %llX", t(s)); continue; }
        const uint64_t of = pagecall::typeHash(f64(s + 8));
        return of == kOwner || of == kOwner2 ? s : no(ws::fmt("the item service belongs to type %llX", (unsigned long long)of));
    }
    return no(ws::fmt("no item service among %u of %u (entries of %u bytes):%s", count, room, size, seen.c_str()));
}
uint64_t service(const pagecall::Found& page, std::string* why = nullptr) { return find(page, why, kItems); }

uint64_t readyService(uint64_t th, const pagecall::Found& page, std::string* why, bool* failed) {
    const uint64_t s = service(page, why);
    if (!s || pagecall::f8(s + 0x10)) return s;
    uint64_t r[4] = {};
    if (!pagecall::call(th, pagecall::shared(), kFnReady, "tattoo item service ready? func_7E6FDE", &s, 1, r, 1, true)) return *failed = true, 0;
    if (!(r[0] & 0xFF)) return *why = "the item service is not ready", 0;
    return service(page, why);
}

int owned(uint64_t th, uint64_t s, uint32_t item, uint64_t (&record)[8]) {
    memset(record, 0, sizeof record);
    const uint64_t a[3] = {s, item, reinterpret_cast<uint64_t>(record)};
    uint64_t r[4] = {};
    if (!pagecall::call(th, pagecall::shared(), kFnOwned, "tattoo owned? func_605414", a, 3, r, 1, true)) return -1;
    return (r[0] & 0xFF) && uint32_t(record[2]) == item ? 1 : 0;
}

bool take(uint64_t th, const pagecall::Found& page, uint32_t item, bool* had, bool* later) {
    uint64_t record[8];
    std::string why;
    bool failed = false;
    const uint64_t s = readyService(th, page, &why, &failed);
    if (!failed && !s && pagecall::moved(page)) return *later = true, false;
    if (!s && !failed) ws::log("tattoo replace: item service: %s", why.c_str());
    const int have = s ? owned(th, s, item, record) : -1;
    const uint64_t s2 = have < 0 ? 0 : service(page);
    if (!s2) return *later = have >= 0 && pagecall::moved(page), false;
    *had = have == 1;
    uint64_t r[4] = {};
    if (have) {
        uint64_t a[14] = {s2};
        memcpy(a + 1, record, sizeof record);
        a[9] = 0xFFFFFFFFull;
        a[12] = 1;
        a[13] = ws::joaat("used");
        return pagecall::call(th, pagecall::shared(), kFnRemove, "tattoo off func_604D72", a, 14, r, 1);
    }
    const uint64_t a[7] = {s2, item, item, 0, 0, 1, 0};
    return pagecall::call(th, pagecall::shared(), kFnUnwear, "tattoo off (not owned) func_606363", a, 7, r, 1);
}

bool drop(uint64_t th, const pagecall::Found& page, bool keepFocus) {
    using pagecall::f64;
    const uint64_t c = pagecall::object(page), scene = c ? f64(c + 0x128) : 0, body = pagecall::typeHash(scene) == kScene ? f64(scene + 0xD8) : 0;
    const uint64_t preview = pagecall::typeHash(body) == kBody ? f64(body + 0x48) : 0;
    if (pagecall::typeHash(preview) != kPreview) return false;
    const uint64_t a[3] = {preview, keepFocus, 0xFFFFFFFFull};
    uint64_t r[4] = {};
    if (pagecall::call(th, pagecall::shared(), kFnDropReady, "tattoo looks made ahead func_5E2A81", a, 3, r, 0, true)) return true;
    off("a script call failed");
    return false;
}

void bought(uint32_t item) {
    const std::vector<uint32_t> around = row(item);
    std::string s;
    std::vector<Victim> v;
    for (const uint32_t o : around)
        if (worn(o)) v.push_back({o}), s += ws::fmt(" %08X", o);
    ws::log("tattoo replace: %08X is new; %zu tattoos cover it by %d %% or more, worn of them: %zu%s", item, around.size(), kPercent, v.size(), s.c_str());
    std::lock_guard<std::mutex> l(g_lock);
    for (const Victim& x : v)
        if (std::none_of(g_victims.begin(), g_victims.end(), [&](const Victim& y) { return y.item == x.item; })) g_victims.push_back(x);
}
void settle() {
    std::vector<Victim> v;
    {
        std::lock_guard<std::mutex> l(g_lock);
        v = g_victims;
    }
    if (v.empty()) return;
    bool open = false, all = false;
    for (Victim& x : v) {
        if (x.state == 1) {
            if (!worn(x.item)) x.state = 2;
            else if (ws::now() - x.at > kGoneMs) x.state = 3;
            if (x.state != 1) ws::log("tattoo replace: %08X (%s) %s", x.item, x.owned ? "owned" : "not owned", x.state == 2 ? "is off" : "is STILL worn");
        }
        open |= x.state < 2;
    }
    {
        std::lock_guard<std::mutex> l(g_lock);
        for (const Victim& x : v)
            for (Victim& y : g_victims)
                if (y.item == x.item && y.state == 1) y.state = x.state;
        if (open || g_victims.size() != v.size()) return;
        all = g_all;
        g_victims.clear();
        g_all = false;
        if (all) tattooclear::finished();
        g_stale = !all;
    }
    std::string s;
    int shown = 0, gone = 0;
    for (const Victim& x : v) {
        if (x.state != 2) continue;
        ++gone;
        const std::string n = shown < 3 ? name(x.item) : "";
        if (!n.empty()) s += (shown++ ? ", " : "") + n;
    }
    if (all) {
        ws::log("tattoo remove all: %d of %zu are off", gone, v.size());
        if (gone < int(v.size())) return ws::notify("%d of %zu tattoos couldn't be removed", int(v.size()) - gone, v.size());
        return;
    }
    if (!gone) return;
    if (!shown) ws::notify(gone == 1 ? "Replaced 1 tattoo" : "Replaced %d tattoos", gone);
    else if (gone > shown) ws::notify("Replaced: %s and %d more", s.c_str(), gone - shown);
    else ws::notify("Replaced: %s", s.c_str());
}
}

bool known(uint32_t item) { return place(item) >= 0; }
std::vector<uint32_t> around(uint32_t item) { return row(item); }
bool covers(uint32_t a, uint32_t b) {
    const std::vector<uint32_t> r = row(a);
    return std::find(r.begin(), r.end(), b) != r.end();
}
int count() { return kTattoos; }
uint32_t id(int i) { return kIds[i]; }
bool wears(uint32_t item) { return worn(item); }
const char* words(uint32_t label) { return text(label); }
bool hasText(uint32_t label) { return text(label) != nullptr; }
bool dropLooks(uint64_t th, const pagecall::Found& page, bool keepFocus) { return !g_off && drop(th, page, keepFocus); }
void stale() {
    std::lock_guard<std::mutex> l(g_lock);
    g_stale = true;
}
bool canTake() {
    std::lock_guard<std::mutex> l(g_lock);
    return !g_off && !g_all && g_victims.empty();
}
uint64_t service(const pagecall::Found& page, uint64_t type) {
    const uint64_t s = find(page, nullptr, type);
    return s && pagecall::f8(s + 0x10) ? s : 0;
}
bool takingAll() {
    std::lock_guard<std::mutex> l(g_lock);
    return g_all;
}
bool takeAll(const std::vector<uint32_t>& list) {
    std::lock_guard<std::mutex> l(g_lock);
    if (g_off || g_all || !g_victims.empty() || list.empty()) return false;
    for (const uint32_t item : list) g_victims.push_back({item});
    g_took = 0;
    return g_all = true;
}
void begin() {
    std::lock_guard<std::mutex> l(g_lock);
    g_watch.clear();
    g_victims.clear();
    g_poll = 0;
    g_off = g_stale = g_found = g_all = false;
    g_misses = 0;
    g_missed.clear();
    ws::detail("tattoo replace: %s, %d tattoos, %d pairs from %d %%", cfg::tattooReplace ? "on" : "off (tattoo_replace = 0)", kTattoos, kPairCount, kPercent);
}
void tick(uint32_t focus, bool stands) {
    if (!cfg::tattooReplace) return;
    const uint64_t now = ws::now();
    std::vector<uint32_t> fresh;
    {
        std::lock_guard<std::mutex> l(g_lock);
        if (stands && focus && place(focus) >= 0) {
            const auto w = std::find_if(g_watch.begin(), g_watch.end(), [&](const Watch& x) { return x.item == focus; });
            if (w != g_watch.end()) w->seen = now;
            else g_watch.push_back({focus, now});
        }
        std::erase_if(g_watch, [&](const Watch& x) { return !x.bought && now - x.seen > kKeepMs; });
        while (g_watch.size() > kMostWatched) {
            const auto w = std::min_element(g_watch.begin(), g_watch.end(), [](const Watch& a, const Watch& b) { return (a.bought ? ~0ull : a.seen) < (b.bought ? ~0ull : b.seen); });
            g_watch.erase(w);
        }
        for (const Watch& x : g_watch)
            if (x.bought) fresh.push_back(x.item);
    }
    for (const uint32_t item : fresh) {
        const bool on = worn(item);
        if (on) bought(item);
        std::lock_guard<std::mutex> l(g_lock);
        for (Watch& x : g_watch)
            if (x.item == item && x.bought && (on || now - x.bought > kWearMs)) {
                x.bought = 0;
                if (!on) ws::log("tattoo replace: %08X is owned but not worn: nothing is taken off", item);
            }
    }
    settle();
}
void step(uint64_t th, const pagecall::Found& page) {
    if (!cfg::tattooReplace || g_off) return;
    uint32_t item = 0;
    bool stale = false, all = false;
    {
        std::lock_guard<std::mutex> l(g_lock);
        stale = g_stale;
        g_stale = false;
        int left = 0;
        for (const Victim& x : g_victims)
            if (!x.state && !left++) item = x.item;
        all = g_all;
        if (all && left == 1 && g_took && ws::now() - g_took < kAllGapMs)
            for (const Victim& x : g_victims)
                if (x.state == 1) return;
    }
    if (stale) {
        if (!drop(th, page, true) && !g_off && pagecall::moved(page)) tattooreplace::stale();
        return;
    }
    if (item) {
        bool had = false, later = false;
        if (all) tattooclear::mark(page), g_took = ws::now();
        const bool ok = take(th, page, item, &had, &later);
        if (later) return;
        ws::log("tattoo replace: %08X: %s", item, !ok ? "the call FAILED" : had ? "taken off and out of the inventory" : "taken off (it was not owned)");
        if (!ok) off("a script call failed");
        std::lock_guard<std::mutex> l(g_lock);
        for (Victim& x : g_victims)
            if ((x.item == item || !ok) && !x.state) x.state = ok ? 1 : 3, x.owned = had, x.at = ws::now();
        return;
    }
    if (++g_poll % kPollSteps) return;
    std::vector<Watch> w;
    {
        std::lock_guard<std::mutex> l(g_lock);
        w = g_watch;
    }
    for (Watch& x : w) {
        uint64_t record[8];
        std::string why;
        bool failed = false;
        const uint64_t s = readyService(th, page, &why, &failed);
        if (failed) return off("a script call failed");
        if (!s) {
            if (pagecall::moved(page)) return;
            if (why != g_missed) ws::log("tattoo replace: item service not found: %s", why.c_str());
            g_missed = why;
            if (++g_misses > kMostMisses) off("the game's item service was not found", false);
            return;
        }
        if (g_misses || !g_found) ws::detail("tattoo replace: item service found");
        g_misses = 0;
        g_found = true;
        g_missed.clear();
        const int have = owned(th, s, x.item, record);
        if (have < 0) return off("a script call failed");
        std::lock_guard<std::mutex> l(g_lock);
        for (Watch& y : g_watch)
            if (y.item == x.item) {
                if (have == 1 && y.owned == 0) y.bought = ws::now();
                y.owned = have;
            }
    }
}
void end(const char* why) {
    std::lock_guard<std::mutex> l(g_lock);
    for (const Victim& x : g_victims) ws::log("tattoo replace: %08X left at step %d (%s)", x.item, x.state, why);
    g_watch.clear();
    g_victims.clear();
    g_all = false;
}
}
