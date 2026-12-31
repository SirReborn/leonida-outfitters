// Wardrobe Studio, the wardrobe page: hold one button to take off everything. All rights reserved.

#include "takeoffall.h"

#include <algorithm>
#include <atomic>
#include <cstring>
#include <mutex>
#include <string>
#include <vector>

#include "config.h"
#include "nofill.h"
#include "pagecall.h"
#include "savedoutfits.h"
#include "scriptcode.h"
#include "takeoff.h"
#include "tattooclear.h"
#include "tattooreplace.h"

namespace takeoffall {
namespace {
using pagecall::f32;
using pagecall::f64;
using pagecall::typeHash;
constexpr uint64_t kData = 0x771440327E34A1B2ull, kScene = 0x1037076E8972316Dull, kBody = 0x79607531A2CA289Cull, kPreview = 0xFCEB10D8DA21AB24ull,
                   kProxy = 0x74F203721A666DBEull  , kStory = 0x3EAC9F7E8CE1A866ull  ;
constexpr uint32_t kFnLook = 0x75FB8C  ,
                   kFnUndress = 0x5E79AD  , kFnPreview = 0x80CEA2  ,
                   kFnSet = 0x5E2E28  ,
                   kFnProxy = 0x2903E0  , kFnStory = 0x2A49D6  ;
constexpr uint32_t kUndressed = 4096;

const scriptcode::Patch kStoryStart{kFnStory, 12, {0x37, 0xAB, 0xC1, 0x3D, 0x84, 0xA4, 0x94, 0x98, 0x45, 0x4C, 0x6E, 0x94}, {}, false, scriptcode::kGamemodes};
constexpr uint64_t kRemove = 0x3E8F0B0;
constexpr uint64_t kFree = 0x3E8EE50;
constexpr uint64_t kItemValid = 0x3E8E030, kBundleValid = 0x3E8DEB0;
constexpr uint64_t kSetOf = 0x1143140;
constexpr uint8_t kSetOfStart[] = {0x56, 0x57, 0x48, 0x83, 0xEC, 0x28, 0x48, 0x8D, 0x3D};
constexpr uint64_t ITEM_INFO = 0x4023EC4D016F5443ull, OUTFIT_SET = 0x0E21C2761D0FB0EBull  ;
constexpr uint32_t kUnderwear = 0x5CED8CF1;
constexpr uint64_t kLookMs = 250, kSettleMs = 2500  , kWaitMs = 4000, kCopyMs = 5000;
constexpr uint32_t kTakeOff = 0x86F9B6B3;

bool g_up = false, g_ready = false;
uint64_t g_lookAt = 0, g_sum = 0;
std::atomic<uint64_t> g_bareSum{0};
std::atomic<bool> g_run{false}, g_ask{false}, g_bare{false}, g_second{false}  ;
std::atomic<int> g_pieces{0};
std::mutex g_lock;
std::vector<uint32_t> g_kits;
std::vector<uint32_t> g_under;
std::string g_whose;
uint64_t g_orderedAt = 0;
bool g_shown = false;
uint64_t g_askAt = 0;
uint32_t g_own = 0;
std::atomic<uint64_t> g_doneAt{0};

bool native2(uint64_t rva, uint64_t a, uint64_t b) {
    alignas(16) uint64_t args[2] = {a, b}, ret[4] = {};
    alignas(16) uint64_t context[32] = {reinterpret_cast<uint64_t>(args), reinterpret_cast<uint64_t>(ret), 2};
    reinterpret_cast<void (*)(void*)>(reinterpret_cast<uint64_t>(getGameBase()) + rva)(context);
    return (ret[0] & 0xFF) != 0;
}
std::vector<uint32_t> kitsIn(uint32_t set) {
    std::vector<uint32_t> out;
    const auto* fn = reinterpret_cast<const uint8_t*>(reinterpret_cast<uint64_t>(getGameBase()) + kSetOf);
    if (!set || uint16_t(set) == 0xFFFF || memcmp(fn, kSetOfStart, sizeof kSetOfStart)) return out;
    const uint64_t list = reinterpret_cast<uint64_t (*)(uint32_t)>(fn)(set), at = list ? f64(list + 8) : 0;
    const uint32_t count = at ? f32(list + 4) : 0;
    for (uint32_t i = 0; i < count && i < 256; ++i) out.push_back(f32(at + i * 8));
    return out;
}
bool has(const std::vector<uint32_t>& list, uint32_t kit) { return std::find(list.begin(), list.end(), kit) != list.end(); }
std::string names(const std::vector<uint32_t>& kits) {
    std::string t;
    for (size_t i = 0; i < kits.size() && i < 24; ++i) t += ws::fmt(" %08X", kits[i]);
    return t.empty() ? " nothing" : t;
}
uint64_t dataOf(uint64_t page) {
    const uint64_t d = page ? f64(page + 0xC8) : 0;
    return typeHash(d) == kData ? d : 0;
}
struct Parts {
    uint64_t page = 0, scene = 0, body = 0, preview = 0, service = 0;
    uint64_t sceneIs = 0, bodyIs = 0, previewIs = 0, serviceIs = 0;
    bool looks() const { return sceneIs == kScene && bodyIs == kBody && previewIs == kPreview; }
    bool serves() const { return serviceIs == kStory || serviceIs == kProxy; }
};
Parts partsOf(uint64_t page) {
    Parts p;
    if (!(p.page = page)) return p;
    p.scene = f64(page + 0xB0), p.sceneIs = typeHash(p.scene);
    if (p.sceneIs == kScene) p.body = f64(p.scene + 0xF0), p.bodyIs = typeHash(p.body);
    if (p.bodyIs == kBody) p.preview = f64(p.body + 0x48), p.previewIs = typeHash(p.preview);
    p.service = f64(page + 0xE0), p.serviceIs = typeHash(p.service);
    return p;
}
void tell(const Parts& p) {
    const auto one = [](const char* what, uint64_t at, uint64_t is, uint64_t want, uint64_t orWant = 0) {
        if (is != want && !(orWant && is == orWant))
            ws::log("take off all:   %s: %s, its type is %016llX and should be %016llX", what, at ? "another one" : "not there", (unsigned long long)is, (unsigned long long)want);
    };
    one("scene (page +B0)", p.scene, p.sceneIs, kScene);
    if (p.sceneIs == kScene) one("copy of the character (scene +F0)", p.body, p.bodyIs, kBody);
    if (p.bodyIs == kBody) one("preview (copy +48)", p.preview, p.previewIs, kPreview);
    one("clothes service (page +E0)", p.service, p.serviceIs, kStory, kProxy);
}
bool orBusy(uint64_t page) {
    __try { *reinterpret_cast<uint32_t*>(page + 0x48) |= 1; return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
void refuse(const char* why) { ws::log("take off all: nothing taken off: %s", why); }

void freeOwn() {
    if (g_own) native2(kFree, g_own, 0);
    g_own = 0;
}
bool good(uint32_t set) { return set && uint16_t(set) != 0xFFFF; }

constexpr uint64_t kRestMs = 700;
constexpr int kBefore = 4, kAfterLines = 40;
struct Seen { uint64_t key = 0, at = 0; bool told = false; } g_seen;
std::string g_before[kBefore];
int g_beforeAt = 0, g_linesLeft = 0;
float real(uint64_t p) {
    const uint32_t u = f32(p);
    float v;
    memcpy(&v, &u, sizeof v);
    return v;
}
std::string stateOf(uint64_t page) {
    const uint64_t s = f64(page + 0xB0), shot = f64(s + 0x78), cam = f64(s + 0x68), rules = f64(f64(s + 0x58) + 0x20), body = f64(s + 0xF0), pre = f64(body + 0x48);
    const uint32_t focus = f32(s + 0x8C);
    const bool piece = focus && (native2(kItemValid, focus, 0) || native2(kBundleValid, focus, 0));
    char t[720];
    snprintf(t, sizeof t, "focus %08X %s %08X, held %X %X %s | list %08X / %08X level %u | view wanted %08X sent %08X | shot %.2f m pitch %.3f, camera %.2f m pitch %.3f flags %X%s | pose %08X zoom pose %08X, "
             "animations %s %s | scene %X zoom %u kept %u/%u | rules %u open %u | page %X limit %u | look %d of %u flags %X",
             focus, piece ? "PIECE of" : "SECTION, class", f32(s + 0x110), f32(page + 0x50), f32(page + 0x54), f64(page + 0x78) ? "one coming off" : "none coming off", f32(s + 0x84), f32(s + 0x88), f32(s + 0x80), f32(s + 0x108), f32(s + 0x250), shot ? real(shot + 0x50) : 0.f, shot ? real(shot + 0x40) : 0.f,
             cam ? real(cam + 0xD0) : 0.f, cam ? real(cam + 0xC0) : 0.f, cam ? f32(cam + 0x40) : 0u, cam == f64(s + 0x248) ? "" : " (NOT the scene's own)", f32(f64(s + 0x160) + 8),
             f32(f64(s + 0x168) + 8), f64(f64(s + 0xD8) + 0x30) ? "yes" : "NO", f64(f64(s + 0xE0) + 0x30) ? "yes" : "NO", f32(s + 0x144), f32(s + 0x264),
             f32(s + 0x25C) & 0xFF, f32(s + 0x260), f32(rules + 8) & 0xFF, f32(f64(rules + 0x10) + 0x10), f32(page + 0x48), f32(page + 0x84), int(f32(pre + 0x60)),
             f32(f64(pre + 0x40) + 0x10), f32(pre + 0x64));
    return t;
}
void diaryPress(uint64_t page) {
    for (int i = 0; i < kBefore; ++i)
        if (std::string& t = g_before[(g_beforeAt + i) % kBefore]; !t.empty()) ws::log("take off all: camera before: %s", t.c_str()), t.clear();
    ws::log("take off all: camera at the press: %s", stateOf(page).c_str());
    g_linesLeft = kAfterLines;
    g_seen = {};
}
void diary(uint64_t page) {
    const uint64_t s = page ? f64(page + 0xB0) : 0;
    if (typeHash(s) != kScene) return g_seen = {}, void();
    const uint64_t key = (uint64_t(f32(s + 0x8C)) << 32 | f32(s + 0x84)) ^ uint64_t(f32(s + 0x88)) * 0x9E3779B97F4A7C15ull;
    if (key != g_seen.key) return g_seen = {key, ws::now()}, void();
    if (g_seen.told || ws::now() - g_seen.at < kRestMs) return;
    g_seen.told = true;
    if (g_linesLeft > 0) --g_linesLeft, ws::log("take off all: camera after: %s", stateOf(page).c_str());
    else g_before[g_beforeAt++ % kBefore] = stateOf(page);
}

bool strip(uint64_t th, Page page, uint32_t set, const std::vector<uint32_t>& kits, const std::vector<uint32_t>& under, int& out) {
    const uint64_t a[2] = {partsOf(page()).preview, set};
    uint64_t r[4] = {};
    if (a[0] && !pagecall::call(th, pagecall::shared(), kFnUndress, "take off all: underwear on func_5E79AD", a, 2, r, 0)) return false;
    for (const uint32_t kit : kits) if (!has(under, kit)) out += native2(kRemove, set, kit);
    return true;
}

bool ownSet(uint64_t th, Page page, uint32_t& set) {
    set = 0;
    const uint64_t a[7] = {partsOf(page()).preview, 0, ws::joaat("base"), 0, kUndressed, 0, 0};
    uint64_t r[4] = {};
    if (!a[0]) return true;
    if (!pagecall::call(th, pagecall::shared(), kFnLook, "take off all: undressed set func_75FB8C", a, 7, r, 1)) return false;
    freeOwn();
    if (good(uint32_t(r[0]))) set = g_own = uint32_t(r[0]);
    return true;
}
bool previewSet(uint64_t th, Page page, uint32_t& set) {
    set = 0;
    const uint64_t a[2] = {partsOf(page()).preview, kUndressed};
    uint64_t r[4] = {};
    if (!a[0]) return true;
    if (!pagecall::call(th, pagecall::shared(), kFnPreview, "take off all: undressed look func_80CEA2", a, 2, r, 1)) return false;
    const uint64_t b[2] = {partsOf(page()).preview, 0};
    if (!b[0]) return true;
    if (!pagecall::call(th, pagecall::shared(), kFnSet, "take off all: its clothes func_5E2E28", b, 2, r, 1)) return false;
    if (good(uint32_t(r[0]))) set = uint32_t(r[0]);
    return true;
}

bool take(uint64_t th, Page page, bool& later) {
    std::vector<uint32_t> kits, under;
    std::string whose;
    {
        std::lock_guard<std::mutex> l(g_lock);
        kits = g_kits;
        under = g_under;
        whose = g_whose;
    }
    bool second = g_second;
    Parts p = partsOf(page());
    if (kits.empty()) return refuse("nothing is worn"), true;
    if (!p.page) return refuse("the page went"), true;
    if (p.service && !p.serves()) return refuse("the page has a clothes service we do not know"), tell(p), true;
    if (!p.looks() || !p.service) {
        if (!g_askAt || ws::now() - g_askAt < kCopyMs) {
            if (!g_askAt) g_askAt = ws::now(), ws::log("take off all: the page is not ready, waiting up to %llu ms for:", (unsigned long long)kCopyMs), tell(p);
            return later = true;
        }
        return refuse("a part of the page is still missing"), tell(p), true;
    }
    const uint32_t who = f32(p.scene + 0x30);
    if (who != ws::kJason && who != ws::kLucia) return refuse("the page is about somebody else"), ws::log("take off all:   character %08X", who), true;
    if (whose != (who == ws::kJason ? "Jason" : "Lucia"))
        return refuse("the page is about the other character"), ws::log("take off all:   the page %08X, the player %s", who, whose.c_str()), true;
    if (f32(p.page + 0x48) & (second ? kPageBusy & ~1u : kPageBusy)) return refuse("the page is busy"), true;
    if (f32(p.page + 0x48) & kPageDeaf) return refuse("the page is zoomed in or closing, it takes no button then"), true;
    const bool story = p.serviceIs == kStory;
    const uint64_t program = story ? scriptcode::gamemodes() : pagecall::shared();
    if (!program || (story && !scriptcode::isGame(program, kStoryStart)))
        return refuse(program ? "the game's clothes function (gamemodes func_2A49D6) is not as expected" : "the game's program gamemodes was not found"), true;

    if (!second) diaryPress(p.page);
    uint64_t r[4] = {};
    uint32_t set = 0;
    int loose = 0;
    if (!second) {
        if (!ownSet(th, page, set)) return false;
        if (!set) ws::log("take off all: no set of our own, taking the undressed preview's"), second = g_second = true;
    }
    if (second && !previewSet(th, page, set)) return false;
    if (!set) return refuse(page() ? "the game made no undressed set" : "the page went"), true;
    if (!strip(th, page, set, kits, under, loose)) return false;
    const std::vector<uint32_t> left = kitsIn(set);
    if (left.empty()) return refuse("our set is empty, the game would put the old clothes on again"), ws::log("take off all:   worn%s, own underwear%s", names(kits).c_str(), names(under).c_str()), true;
    p = partsOf(page());
    if (!p.preview || !p.serves() || (p.serviceIs == kStory) != story || f32(p.scene + 0x30) != who || !orBusy(p.page)) return refuse("the page went"), true;
    nofill::tookOff();

    uint64_t c[15] = {p.service, who};
    c[2 + 0x18 / 8] = 1;
    c[2 + 0x28 / 8] = set;
    c[13] = 1;
    if (!pagecall::call(th, program, story ? kFnStory : kFnProxy, story ? "take off all: put on gamemodes func_2A49D6" : "take off all: put on func_2903E0", c, 15, r, 1)) return false;
    if (story && !uint32_t(r[0])) return refuse("the game's clothes service did not take the order"), true;
    g_bareSum = 0;
    g_doneAt = g_orderedAt = ws::now();
    ws::log("take off all: ordered from the %s with %s: %zu pieces worn, %d taken out by kit, the rest by the game's undress step (set %08X, order %X)",
            story ? "story's clothes service" : "store's clothes service", second ? "the preview's set (second way)" : "our own set", kits.size(), loose, set, uint32_t(r[0]));
    ws::log("take off all:   worn%s | the set%s | own underwear%s", names(kits).c_str(), names(left).c_str(), names(under).c_str());
    return true;
}
bool button(uint64_t th, Page page, bool on) {
    using namespace tattooclear;
    const auto set = [&](uint32_t fn, const char* what, uint64_t v) {
        const uint64_t a[2] = {dataOf(page()), v};
        uint64_t r[4] = {};
        return a[0] && pagecall::call(th, pagecall::shared(), fn, what, a, 2, r, 0, true);
    };
    return (!on || set(kHoldLabel, "take off all: text func_29B4DE", label())) && set(kHoldEnable, "take off all: enable func_29B427", on) &&
           set(kHoldShow, "take off all: show func_29B370", on);
}
void look(const Ped& who) {
    const uint64_t sum = takeoff::wornSum(who);
    if (!sum || sum == g_sum) return;
    static uint32_t worn[512];
    const int n = takeoff::wornKits(who, worn, 512);
    std::vector<uint32_t> off;
    const std::string name = ws::who(who);
    const uint32_t lead = name == "Jason" ? ws::kJason : name == "Lucia" ? ws::kLucia : 0;
    std::vector<uint32_t> under;
    if (lead) under = kitsIn(vh::invoke<uint32_t>(OUTFIT_SET, uint64_t(lead), uint64_t(kUnderwear)));
    for (int i = 0; i < n; ++i) {
        alignas(16) uint32_t info[16] = {};
        if (vh::invoke<bool>(ITEM_INFO, uint64_t(worn[i]), reinterpret_cast<uint64_t>(info), uint64_t(0)) && comesOff(info[1], info[2], ws::joaat("clothing")) && !has(under, worn[i])) off.push_back(worn[i]);
    }
    const uint64_t done = g_doneAt;
    const auto fresh = std::find_if(off.begin(), off.end(), [](uint32_t kit) { return !has(g_kits, kit); });
    const bool kept = std::any_of(off.begin(), off.end(), [](uint32_t kit) { return has(g_kits, kit); });
    if (done && fresh != off.end() && (kept || g_bareSum)) {
        ws::log("take off all: %08X came on after %llu ms: the player's own change, no longer waiting for the order", *fresh, (unsigned long long)(ws::now() - done));
        g_doneAt = 0;
        g_second = false;
    } else if (done) {
        g_bareSum = sum;
        ws::log("take off all: %d of %zu pieces are still on after %llu ms", int(off.size()), g_kits.size(), (unsigned long long)(ws::now() - done));
        if (!off.empty()) ws::log("take off all:   on:%s", names(off).c_str());
    }
    g_sum = sum;
    g_bare = sum == g_bareSum;
    g_pieces = int(off.size());
    std::lock_guard<std::mutex> l(g_lock);
    g_kits = std::move(off);
    g_under = std::move(under);
    g_whose = name;
}
}

void tick(bool up, const Ped& who) {
    if (up && !g_up) {
        g_up = true;
        g_sum = g_bareSum = g_doneAt = 0;
        g_ask = g_bare = g_second = false;
        g_pieces = 0;
        const char* off = cfg::takeOffAll ? tattooreplace::words(kTakeOff) : nullptr;
        const bool english = !off || !strcmp(off, "Take Off");
        g_ready = cfg::takeOffAll && tattooclear::borrow(english ? "Take Off All" : off);
        g_run = g_ready;
        if (g_ready) ws::log("take off all: ready");
        else if (cfg::takeOffAll) ws::log("take off all: no button on this page");
    } else if (!up && g_up) {
        g_up = g_run = false;
        if (g_ready) tattooclear::giveBack();
        g_ready = false;
    }
    if (!g_ready) return;
    if (ws::now() - g_lookAt >= kLookMs) g_lookAt = ws::now(), look(who);
    if (const uint64_t done = g_doneAt; done && ws::now() - done > (g_bareSum ? kSettleMs : kWaitMs)) {
        const bool changed = g_bareSum != 0, again = !changed && !g_second;
        if (!changed) ws::log("take off all: the clothes on the body did NOT change in %llu ms%s", (unsigned long long)kWaitMs, again ? ": trying the second way" : ", nor the second way");
        g_doneAt = 0;
        if (again) g_second = true, g_ask = true;
    }
    if (tattooclear::held()) {
        ws::log("take off all: button held, %d pieces", g_pieces.load());
        if (!g_doneAt) g_second = false, g_ask = true;
    }
}
bool leave(uint64_t th, Page page) {
    if (g_linesLeft > 0 && page()) ws::log("take off all: camera as the page closes: %s", stateOf(page()).c_str());
    g_linesLeft = 0;
    g_orderedAt = 0;
    g_seen = {};
    for (std::string& t : g_before) t.clear();

    if (!g_shown) return true;
    if (!dataOf(page())) return g_shown = false, ws::log("take off all: the page went with the button still shown"), true;
    if (!button(th, page, false)) return false;
    g_shown = false;
    ws::detail("take off all: button hidden, the page is closing");
    return true;
}
bool step(uint64_t th, Page page) {
    if (!g_run) return g_askAt = 0, leave(th, page);
    if (g_own && g_bareSum && !g_doneAt) freeOwn();
    if (savedoutfits::here()) return g_ask = false, true;
    if (g_ask.exchange(false)) {
        bool later = false;
        if (!take(th, page, later)) return false;
        if (later) g_ask = true;
        else g_askAt = 0;
    }
    const uint64_t p = page(), d = dataOf(p);
    diary(p);
    if (g_orderedAt && !(f32(p + 0x48) & 1)) ws::log("take off all: the page was told it is done after %llu ms", (unsigned long long)(ws::now() - g_orderedAt)), g_orderedAt = 0;
    if (!d) return g_shown = false, true;
    const uint32_t shown = f32(d + 0xC);
    const bool have = (shown & kHoldBit) != 0, want = wanted(g_pieces, g_bare, shown, f32(p + 0x48), f64(p + 0x40) != 0);
    if (want == have) return true;
    if (!button(th, page, want)) return false;
    if (g_shown != want) ws::detail("take off all: button %s", want ? "shown" : "hidden");
    g_shown = want;
    return true;
}
}
