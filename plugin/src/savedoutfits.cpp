// Wardrobe Studio: the section Saved Outfits on our clothes page. All rights reserved.

#include "savedoutfits.h"

#include <atomic>
#include <cstring>
#include <memory>
#include <mutex>
#include <string>
#include <vector>

#include "config.h"
#include "pagecall.h"
#include "savedrule.h"
#include "scriptcode.h"
#include "takeoff.h"
#include "takeoffall.h"
#include "tattooclear.h"
#include "tattooreplace.h"

namespace savedoutfits {
namespace {
using namespace savedrule;
using pagecall::f32;
using pagecall::f64;
using pagecall::typeHash;
constexpr uint64_t kScene = 0x1037076E8972316Dull, kBody = 0x79607531A2CA289Cull, kPreview = 0xFCEB10D8DA21AB24ull, kStory = 0x3EAC9F7E8CE1A866ull,
                   kData = 0x771440327E34A1B2ull, kRow = 0x780B2A16ECBFBC72ull, kPanel = 0x6C684CC52E6DEC8Eull  ;
constexpr uint64_t kOwner = 0x038FA463B2307109ull, kOwner2 = 0x7B3115A08EE7C802ull, kServices = 0x2EE50BAC171564EFull, kItems = 0x0A72FDD31C2E680Cull;
constexpr uint32_t kFnShow = 0x80E187  , kFnWornLook = 0x80E22A  , kFnDelete = 0x76BED7  ,
                   kFnNumber = 0x0BF2A7  ;
constexpr uint32_t kFnWear = 0x27E328  , kFnSave = 0x24CB7A  ;
constexpr uint32_t kFnSaveShow = 0x29B1BB, kFnSaveOn = 0x29B272, kFnSaveText = 0x29B329;
constexpr uint32_t kFnRows = 0x6BD058  , kFnFocus = 0x90FFBA  ;
constexpr uint32_t kSaveBit = 16, kSelectBit = 8, kRowBit = 1024;
constexpr uint64_t kTick = 0x3DBC53CCE0D7040Full, kDraft = 0x24C76945B0127B16ull;

const scriptcode::Patch kShared[] = {
    {kFnShow, 24, {0x37, 0xAB, 0x75, 0x03, 0x8B, 0x0D, 0x14, 0xB7, 0xAD, 0x94, 0xA7, 0xB6, 0xDD, 0x0B, 0x8D, 0xE6, 0x03, 0x8B, 0x0D, 0xA0, 0x87, 0x85, 0xC6, 0x06}},
    {kFnWornLook, 24, {0x37, 0xAB, 0x25, 0x03, 0x8B, 0x0D, 0x14, 0xB7, 0xAD, 0x94, 0xA7, 0xB6, 0xDD, 0x0B, 0x8D, 0xE6, 0x7A, 0x08, 0xDD, 0x0B, 0xE4, 0x37, 0xAD, 0xF1}},
    {kFnDelete, 24, {0x37, 0xAB, 0x67, 0x03, 0x8B, 0x85, 0x68, 0x40, 0xE0, 0xEA, 0xC2, 0x60, 0x63, 0x03, 0x4F, 0x5E, 0x01, 0xD9, 0x4F, 0x5E, 0x1F, 0xCD, 0x05, 0xAC}},
    {kFnRows, 24, {0xD6, 0x96, 0xAA, 0xEB, 0xA7, 0xB6, 0x03, 0x8B, 0xE5, 0x14, 0xB7, 0xDB, 0x94, 0xA7, 0xB6, 0x50, 0x62, 0x7A, 0x08, 0x38, 0xC1, 0xAD, 0xF1, 0x5D}},
    {kFnFocus, 24, {0xD6, 0x96, 0x4F, 0xFB, 0xA7, 0xB6, 0x03, 0x8B, 0xF5, 0x68, 0x40, 0xE0, 0x8D, 0x32, 0x97, 0xB8, 0x65, 0xB7, 0x8C, 0x19, 0xB7, 0x94, 0x98, 0x51}},
    {kFnNumber, 3, {0x37, 0xAB, 0x7B}}};
const scriptcode::Patch kModes[] = {
    {kFnWear, 11, {0x37, 0xAB, 0x15, 0x03, 0x8B, 0x25, 0xB7, 0x8C, 0x3E, 0x5D, 0x85}, {}, false, scriptcode::kGamemodes},
    {kFnSave, 24, {0x37, 0xAB, 0x75, 0x03, 0x8B, 0x25, 0xB7, 0x8C, 0x3E, 0x5D, 0x85, 0x68, 0x40, 0xAA, 0xA2, 0xF0, 0x11, 0xD7, 0x32, 0xAA, 0x50, 0x62, 0x19, 0xB7}, {}, false, scriptcode::kGamemodes}};

constexpr uint64_t OUTFIT_SET = 0x0E21C2761D0FB0EBull, OUTFIT_NAME = 0xD8FB6FBC27A4DA76ull, OUTFIT_NUMBER = 0x0ACC0AA2A49B0ABFull, ITEM_INFO = 0x4023EC4D016F5443ull,
                   TRANSIENT_FLAG = 0x61A08CBC8E835091ull, INV_ID_FROM_PED = 0x5C09919CEC2DCB5Dull, INV_COUNT = 0x0368842118780FA2ull;
constexpr uint64_t kGetSet = 0x3E85A00, kSetNumber = 0x3E91590, kSetName = 0x3E915E0, kTellScreen = 0x44CC9A0  ;
constexpr uint64_t kSetOf = 0x1143140;
constexpr uint8_t kSetOfStart[] = {0x56, 0x57, 0x48, 0x83, 0xEC, 0x28, 0x48, 0x8D, 0x3D};
constexpr uint64_t kShop = 0xABB8E50;
constexpr uint64_t kLookMs = 250, kListMs = 1000, kActMs = 3000, kRetryMs = 400, kSettleMs = 1000, kFollowMs = 2500;
constexpr int kTries = 5;

struct View {
    uint32_t who = 0;
    int n = 0;
    uint32_t item[kMost] = {}, name[kMost] = {};
    int to[kMost] = {};
    int places = 0;
    Slot place[kMost];
    bool owned = false, saved = false  , strips = false;
    uint32_t notSaved = 0;
    const Slot* at(int row) const { return to[row] < 0 ? nullptr : &place[to[row]]; }
    bool filled(int row) const { const Slot* s = at(row); return s && s->filled(); }
    bool canSave() const { return owned && !saved && firstEmpty(place, places) >= 0; }
};
std::mutex g_lock;
View g_view;
struct Ask { bool asked = false; Act act = Act::kWear; uint64_t at = 0; uint32_t item = 0; } g_ask;
std::atomic<bool> g_run{false}, g_here{false};
std::atomic<int> g_focus{-1}, g_pressRow{-1};
std::atomic<bool> g_pressed{false}, g_held{false}, g_look{false};
std::atomic<int> g_said{0};
std::atomic<uint32_t> g_button{0};
std::atomic<uint64_t> g_actAt{0};
std::atomic<const char*> g_refused{nullptr};

bool g_up = false, g_hooked = false, g_told = false;
std::vector<uint32_t> g_list;
int g_placeCount = 0;
Slot g_places[kMost];
std::vector<uint32_t> g_kits[kMost];
std::string g_words[kMost + 1];
int g_turn[kMost + 1] = {};
uint64_t g_lookAt = 0, g_listAt = 0, g_bodySum = 0;
std::vector<uint32_t> g_clothes;
bool g_owned = false;
std::atomic<uint64_t> g_changedAt{0};

struct Shown { uint32_t want = 0; int row = -1, look = -1, tries = 0; uint64_t at = 0; bool on = false; } g_shown;
struct Follow { uint32_t hash = 0; int from = -1, tries = 0; uint64_t since = 0; } g_follow;
bool g_ourHold = false, g_oddRow = false, g_oddPanel = false;
int g_saidRow = -1;
uint32_t g_saidLook = 0;
std::atomic<int> g_saidLooks{0};
uint32_t g_ourSave = 0;

struct Text { uint64_t vtable; const char* words; char room[120]; };
std::atomic<Text*> g_texts[4096] = {};
constexpr uint32_t kPlainText = 0x6501A20;

uint64_t base() { return reinterpret_cast<uint64_t>(getGameBase()); }
uint64_t native(uint64_t rva, uint64_t a, uint64_t b = 0, uint64_t c = 0) {
    alignas(16) uint64_t args[4] = {a, b, c}, ret[4] = {};
    alignas(16) uint64_t context[32] = {reinterpret_cast<uint64_t>(args), reinterpret_cast<uint64_t>(ret), 3};
    reinterpret_cast<void (*)(void*)>(base() + rva)(context);
    return ret[0];
}
void fill(Slot& s, uint32_t set, std::vector<uint32_t>* kits) {
    s.set = set, s.pieces = 0, s.sum = 0;
    if (kits) kits->clear();
    const auto* fn = reinterpret_cast<const uint8_t*>(base() + kSetOf);
    if (uint16_t(set) == 0xFFFF || memcmp(fn, kSetOfStart, sizeof kSetOfStart)) return;
    const uint64_t list = reinterpret_cast<uint64_t (*)(uint32_t)>(fn)(set), at = list ? f64(list + 8) : 0;
    const uint32_t count = at ? f32(list + 4) : 0;
    if (count > 256) return;
    if (count) s.sum = 0xCBF29CE484222325ull;
    for (uint32_t k = 0; k < count; ++k) {
        s.sum = (s.sum ^ f64(at + k * 8)) * 0x100000001B3ull;
        if (kits) kits->push_back(f32(at + k * 8));
    }
    s.pieces = int(count);
}
bool has(const std::vector<uint32_t>& list, uint32_t v) { for (const uint32_t x : list) if (x == v) return true; return false; }

bool walk(uint64_t node, int depth, int& budget, std::vector<uint32_t>& out) {
    if (!node || depth > 8 || --budget < 0) return false;
    if (f32(node) == kNode) {
        const uint64_t rows = f64(node + 0x28);
        const uint32_t n = f32(node + 0x30) & 0xFFFF;
        for (uint32_t i = 0; rows && i < n && out.size() < size_t(kMost); ++i) if (const uint32_t item = f32(rows + 24ull * i)) out.push_back(item);
        return true;
    }
    const uint64_t kids = f64(node + 0x18);
    const uint32_t n = f32(node + 0x20) & 0xFFFF;
    for (uint32_t i = 0; kids && i < n; ++i) if (walk(f64(kids + 8ull * i), depth + 1, budget, out)) return true;
    return false;
}
std::vector<uint32_t> readList(uint32_t menu) {
    std::vector<uint32_t> out;
    const uint64_t root = f64(base() + kShop), menus = root ? f64(root + 0x10) : 0;
    const uint32_t n = menus ? f32(root + 0x18) & 0xFFFF : 0;
    int budget = 4096;
    for (uint32_t i = 0; i < n; ++i) {
        const uint64_t m = menus + 40ull * i;
        if (f32(m) != menu) continue;
        const uint64_t nodes = f64(m + 8);
        const uint32_t k = f32(m + 0x10) & 0xFFFF;
        for (uint32_t j = 0; nodes && j < k; ++j) if (walk(f64(nodes + 8ull * j), 1, budget, out)) return out;
    }
    return out;
}
uint32_t leadOf(const Ped& who) {
    const std::string name = ws::who(who);
    return name == "Jason" ? ws::kJason : name == "Lucia" ? ws::kLucia : 0;
}
void readPlaces(uint32_t lead) {
    const std::vector<uint32_t> list = readList(lead == ws::kJason ? kMenuJason : kMenuLucia);
    if (list == g_list) return;
    Slot now[kMost];
    int n = 0, current = 0;
    std::vector<uint32_t> seen;
    for (const uint32_t item : list) {
        if (item == kCurrentItem && !current) { current = 1; continue; }
        alignas(16) uint32_t info[16] = {};
        if (!vh::invoke<bool>(ITEM_INFO, uint64_t(item), reinterpret_cast<uint64_t>(info), uint64_t(0)) || !info[6] || has(seen, info[6])) {
            ws::log("saved outfits: row %08X left out: it names no outfit of its own (%08X)", item, info[6]);
            continue;
        }
        seen.push_back(info[6]);
        now[n].item = item, now[n].hash = info[6];
        ++n;
    }
    if (int(list.size()) != n + current) return void(g_list.clear());
    for (int i = 0; i < kMost; ++i) g_places[i] = now[i];
    g_list = list, g_placeCount = n;
    ws::log("saved outfits: the list has %d places%s", n, current ? "" : " and no row for Current Outfit (an older pack)");
}
void wearing(const Ped& who) {
    const uint64_t sum = takeoff::wornSum(who);
    if (!sum || sum == g_bodySum) return;
    if (g_bodySum) g_changedAt = ws::now();
    static uint32_t worn[512];
    const int n = takeoff::wornKits(who, worn, 512);
    const uint64_t inv = uint64_t(int64_t(vh::invoke<int32_t>(INV_ID_FROM_PED, who)));
    std::vector<uint32_t> clothes;
    bool owned = n > 0;
    for (int i = 0; i < n; ++i) {
        alignas(16) uint32_t info[16] = {};
        if (!vh::invoke<bool>(ITEM_INFO, uint64_t(worn[i]), reinterpret_cast<uint64_t>(info), uint64_t(0)) || !takeoffall::comesOff(info[1], info[2], ws::joaat("clothing"))) continue;
        clothes.push_back(worn[i]);

        if (info[1] == ws::joaat("ci_category_wardrobe_hat") || info[1] == 0x3D13303B || info[1] == 0x04D4C7F4 || info[1] == 0x47D7C9DA) continue;
        if (vh::invoke<int32_t>(INV_COUNT, inv, uint64_t(worn[i]), uint64_t(0)) <= 0 && vh::invoke<int32_t>(INV_COUNT, inv, uint64_t(worn[i]), uint64_t(1)) <= 0) {
            if (owned) ws::log("saved outfits: saving is greyed out: the worn piece %08X is not owned", worn[i]);
            owned = false;
        }
    }
    g_clothes = std::move(clothes);
    g_owned = owned;
    g_bodySum = sum;
}
uint32_t say(int r, const std::string& t) {
    if (t != g_words[r] || !g_texts[textName(r, g_turn[r]) & 4095].load(std::memory_order_relaxed)) {
        auto* x = static_cast<Text*>(HeapAlloc(GetProcessHeap(), HEAP_ZERO_MEMORY, sizeof(Text)));
        if (!x) return textName(r, g_turn[r]);
        g_turn[r] = g_turn[r] + 1 & 63;
        x->vtable = base() + kPlainText;
        strncpy(x->room, t.c_str(), sizeof x->room - 1);
        x->words = x->room;
        g_texts[textName(r, g_turn[r]) & 4095].store(x, std::memory_order_release);
        g_words[r] = t;
    }
    return textName(r, g_turn[r]);
}
void publish(uint32_t lead) {
    const int n = g_placeCount, top = int(g_list.size()) - n;
    View v;
    v.who = lead, v.n = n + top, v.places = n, v.owned = g_owned;
    v.strips = vh::invoke<bool>(TRANSIENT_FLAG, PLAYER::GET_PLAYER_INDEX(), 8);
    const char* pattern = tattooreplace::words(kNameAndNumber);
    const std::string both = pattern ? pattern : "";
    for (int i = 0; i < n; ++i) {
        Slot& p = g_places[i];
        Slot now = p;
        fill(now, vh::invoke<uint32_t>(OUTFIT_SET, uint64_t(lead), uint64_t(p.hash)), &g_kits[i]);
        now.label = vh::invoke<uint32_t>(OUTFIT_NAME, uint64_t(lead), uint64_t(p.hash));
        now.number = vh::invoke<int32_t>(OUTFIT_NUMBER, uint64_t(lead), uint64_t(p.hash));
        now.worn = now.filled() && !g_clothes.empty();
        for (const uint32_t k : g_clothes) now.worn = now.worn && has(g_kits[i], k);
        for (const uint32_t k : g_kits[i]) {
            if (!now.worn || has(g_clothes, k)) continue;
            alignas(16) uint32_t info[16] = {};
            if (vh::invoke<bool>(ITEM_INFO, uint64_t(k), reinterpret_cast<uint64_t>(info), uint64_t(0)) && takeoffall::comesOff(info[1], info[2], ws::joaat("clothing"))) now.worn = false;
        }
        if (g_told && !now.same(p) && ws::now() - g_actAt > kActMs)
            ws::log("saved outfits: place %d (%08X) CHANGED WITHOUT A PRESS: %d pieces, was %d", i + 1, p.hash, now.pieces, p.pieces);
        p = now;
        v.place[i] = now;
        v.saved |= now.worn;
    }
    v.to[0] = -1;
    order(v.place, n, v.to + top);
    static const Slot none;
    for (int r = 0; r < v.n; ++r) {
        const bool now = !v.at(r);
        const Slot& s = now ? none : *v.at(r);
        v.item[r] = g_list[size_t(r)];
        const char* own = tattooreplace::words(s.filled() ? s.label ? s.label : kOutfit : now ? kCurrent : kEmpty);
        const std::string name = own ? own : "";
        std::string t = s.filled() ? words(s, name.c_str(), both.c_str()) : name;
        if (t.empty()) t = s.filled() ? "Outfit " + std::to_string(s.number + 1) : now ? "Current Outfit" : "Empty";
        v.name[r] = say(r, t);
    }
    {
        const char* w = tattooreplace::words(kNotSaved);
        std::string t = w ? w : "~1~ not saved";
        const char* o = tattooreplace::words(kOutfitWord);
        if (const size_t at = t.find("~1~"); at != std::string::npos) t.replace(at, 3, o ? o : "Outfit");
        v.notSaved = say(kMost, t);
    }
    if (!g_told) {
        int filled = 0;
        for (int i = 0; i < n; ++i) filled += v.place[i].filled();
        ws::log("saved outfits: %d of %d places are filled", filled, n);
        g_told = true;
    }
    std::lock_guard<std::mutex> l(g_lock);
    g_view = v;
}

struct Parts { uint64_t page = 0, data = 0, scene = 0, body = 0, preview = 0, service = 0; };
uint64_t one(uint64_t at, uint64_t type) { return at && typeHash(at) == type ? at : 0; }
Parts partsOf(uint64_t page) {
    Parts p;
    if (!(p.page = page)) return p;
    p.data = one(f64(page + 0xC8), kData);
    p.scene = one(f64(page + 0xB0), kScene);
    if (p.scene) p.body = one(f64(p.scene + 0xF0), kBody);
    if (p.body) p.preview = one(f64(p.body + 0x48), kPreview);
    p.service = one(f64(page + 0xE0), kStory);
    return p;
}
uint64_t itemsOf(uint64_t page) {
    const uint64_t who = page ? f64(page + 0xA0) : 0, type = typeHash(who);
    if (type != kOwner && type != kOwner2) return 0;
    const uint64_t all = one(f64(who + 0x20), kServices), list = all ? f64(all + 0x10) : 0;
    const uint32_t size = list ? f32(list + 0x10) : 0, count = list ? f32(all + 0x18) : 0, room = list ? f32(list + 8) : 0;
    if (size < 0x18 || size > 0x40 || (size & 7)) return 0;
    for (uint32_t i = 0; i < count && i < room && i < 256; ++i)
        if (const uint64_t s = one(f64(list + 0x28 + uint64_t(size) * i + 0x10), kItems)) return s;
    return 0;
}
template <class T> bool poke(uint64_t at, T v) {
    __try { *reinterpret_cast<T*>(at) = v; return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
template <class T> void tell(uint64_t at, T v) { if (poke(at, v)) native(kTellScreen, at); }
bool sharedStarts(uint32_t fn) {
    const uint64_t s = pagecall::shared();
    for (const auto& p : kShared) if (p.offset == fn) return s && scriptcode::isGame(s, p);
    return false;
}
bool modesStart(uint32_t fn) {
    const uint64_t m = scriptcode::gamemodes();
    for (const auto& p : kModes) if (p.offset == fn) return m && scriptcode::isGame(m, p);
    return false;
}
Slot live(uint32_t who, uint32_t hash) {
    Slot s;
    s.hash = hash;
    fill(s, uint32_t(native(kGetSet, who, hash)), nullptr);
    return s;
}
bool canWear(const View& v, int row) { const Slot* s = v.at(row); return s && s->filled() && !s->worn; }

uint64_t paint(const Parts& p, const View& v, int focus) {
    uint64_t mine = 0;
    const uint64_t grid = p.data ? f64(p.data + 0x110) : 0, list = grid ? f64(grid + 0x10) : 0, arr = list ? f64(list + 8) : 0;
    if (!arr || f32(arr + 0x10) != 8) return 0;
    const uint32_t count = f32(list + 0x10), room = f32(arr + 8);
    for (uint32_t i = 0; i < count && i < room && i < 512; ++i) {
        const uint64_t t = one(f64(arr + 0x28 + 8ull * i), kRow);
        if (!t) continue;
        const uint32_t name = f32(t + 0xC);
        int row = -1;
        if (isText(name)) row = rowOf(name);
        else for (int r = 0; r < v.n; ++r) if (v.item[r] == name) row = r;
        if (row < 0 || row >= v.n) continue;
        if (f64(t + 0x10)) {
            if (!g_oddRow) ws::log("saved outfits: row %d has a made text, its name is left alone", row + 1);
            g_oddRow = true;
            continue;
        }
        const Slot* s = v.at(row);
        const bool filled = s && s->filled(), worn = filled && s->worn, saveable = !s && v.owned && !v.saved;
        const bool bright = filled || saveable;
        if (row == focus) mine = t;
        if (name != v.name[row]) tell<uint32_t>(t + 0xC, v.name[row]);
        if (f32(t + 0x2C) >> 16 & 0xFF) tell<uint8_t>(t + 0x2E, 0);
        if ((f32(t + 0x1C) >> 16 & 0xFF) != uint32_t(bright)) tell<uint8_t>(t + 0x1E, bright);
        const uint64_t sign = worn ? kTick : saveable ? kDraft : 0;
        const uint32_t colour = saveable ? 7 : 0;
        if (f64(t + 0x80) != sign) tell<uint64_t>(t + 0x80, sign);
        if ((f32(t + 0x7C) & 0xFF) != uint32_t(sign != 0)) tell<uint8_t>(t + 0x7C, sign != 0);
        if (f32(t + 0x88) != colour) tell<uint32_t>(t + 0x88, colour);
        const bool wear = canWear(v, row);
        if (wear && f32(t + 0x28) != kWear) tell<uint32_t>(t + 0x28, kWear);

        const uint64_t g = f64(t + 0x110);
        const bool up = !g || (!(f32(g + 8) & 0xFF) && (f32(g + 0x3C) == 1 || f32(g + 0x3C) == 3));
        const bool on = wear && !v.strips && up && (!g || ((f32(g + 0x10) & ~f32(g + 0x18)) & kRowBit)), shown = wear && up && (!g || ((f32(g + 0xC) & ~f32(g + 0x14)) & kRowBit));
        if (g && ((f32(t + 0x118) & 0xFF) != uint32_t(wear && !v.strips) || (f32(t + 0x118) >> 8 & 0xFF) != uint32_t(wear))) poke<uint8_t>(t + 0x118, wear && !v.strips), poke<uint8_t>(t + 0x119, wear);
        if ((f32(t + 0x2C) & 0xFF) != uint32_t(on)) tell<uint8_t>(t + 0x2C, on);
        if ((f32(t + 0x2C) >> 8 & 0xFF) != uint32_t(shown)) tell<uint8_t>(t + 0x2D, shown);
    }
    return mine;
}
void sayLook(uint64_t t, int row) {
    const uint64_t g = t ? f64(t + 0x110) : 0;
    const uint32_t enabled = t ? f32(t + 0x1C) >> 16 & 0xFF : 0, select = t ? f32(t + 0x2C) & 0xFFFF : 0, sign = t ? f32(t + 0x7C) & 0xFF : 0;
    const uint32_t now = uint32_t(row + 1) << 8 | (t != 0) << 5 | (enabled != 0) << 4 | ((select & 0xFF) != 0) << 3 | (select >> 8 != 0) << 2 | (sign != 0) << 1 | 1;
    if (now == g_saidLook) return;
    g_saidLook = now;
    if (++g_saidLooks > 80) return;
    if (!t) return ws::log("saved outfits: row %d after our paint: the page has not made it", row + 1);
    ws::log("saved outfits: row %d after our paint: %s, Select %s %s (words %08X), sign %s; gate: %s, state %u, shown %X not %X, on %X not %X", row + 1, enabled ? "bright" : "dark", select >> 8 ? "shown" : "hidden",
            select & 0xFF ? "on" : "off", f32(t + 0x28), sign ? "yes" : "no", g ? "there" : "none", g ? f32(g + 0x3C) : 0, g ? f32(g + 0xC) : 0, g ? f32(g + 0x14) : 0, g ? f32(g + 0x10) : 0, g ? f32(g + 0x18) : 0);
}
bool value(uint64_t th, Page page, uint32_t fn, const char* what, uint64_t v) {
    const uint64_t a[2] = {partsOf(page()).data, v};
    uint64_t r[4] = {};
    return !a[0] || pagecall::call(th, pagecall::shared(), fn, what, a, 2, r, 0, true);
}

void beside(const Parts& p, const View& v, int row) {
    const uint64_t b = p.data ? one(f64(p.data + 0xF8), kPanel) : 0;
    if (!b) {
        if (!g_oddPanel) ws::log("saved outfits: what stands beside the list is not as expected: the page's words stay");
        g_oddPanel = true;
        return;
    }
    if (f64(b + 0x78)) return;
    const Slot* s = v.at(row);
    const bool filled = v.filled(row), worn = filled && s->worn, room = firstEmpty(v.place, v.places) >= 0;
    const uint32_t words = wordsFor(!s, filled, worn, v.owned, v.saved, room, v.notSaved);
    const uint64_t sign = worn ? kTick : words && words == v.notSaved ? kDraft : 0;
    if (f32(b + 0x70) != words) tell<uint32_t>(b + 0x70, words);
    if ((f32(b + 0x58) & 0xFF) != uint32_t(words != 0)) tell<uint8_t>(b + 0x58, words != 0);
    if (f64(b + 0x60) != sign) tell<uint64_t>(b + 0x60, sign);
    if ((f32(b + 0x68) & 0xFF) != uint32_t(sign != 0)) tell<uint8_t>(b + 0x68, sign != 0);
    const uint32_t colour = sign == kDraft ? 7 : 0;
    if (f32(b + 0x6C) != colour) tell<uint32_t>(b + 0x6C, colour);
    if (f32(b + 0x44)) tell<uint32_t>(b + 0x44, 0);
}
void sayRow(const Parts& p, const View& v, int row) {
    if (row == g_saidRow) return;
    g_saidRow = row;
    if (++g_said > 80) return;
    const uint64_t d = p.data, b = d ? one(f64(d + 0xF8), kPanel) : 0;
    const Slot* s = v.at(row);
    ws::log("saved outfits: row %d in focus (%s%s), the page has: words %08X, look %u, Select %s %s; save %s%s%s%s", row + 1, !s ? "current outfit" : s->filled() ? "filled" : "empty", s && s->worn ? ", worn" : "",
            b ? f32(b + 0x70) : 0, b ? f32(b + 0x44) : 0, d && (f32(d + 0xC) & kSelectBit) ? "shown" : "hidden", d && (f32(d + 0x10) & kSelectBit) ? "on" : "off",
            v.canSave() ? "possible" : "not possible:", v.owned ? "" : " a worn piece is not owned", v.saved ? " what is worn is saved already" : "", firstEmpty(v.place, v.places) < 0 ? " no free place" : "");
}
bool prompts(uint64_t th, Page page, bool hold, uint32_t save  , bool on) {
    const uint64_t d = partsOf(page()).data;
    if (!d) return true;
    const uint32_t shown = f32(d + 0xC), enabled = f32(d + 0x10);
    if (hold ? !(shown & takeoffall::kHoldBit) || f32(d + 0xA4) != kDelete : (shown & takeoffall::kHoldBit) != 0) {
        if ((hold && !value(th, page, tattooclear::kHoldLabel, "saved outfits: text func_29B4DE", kDelete)) || !value(th, page, tattooclear::kHoldEnable, "saved outfits: enable func_29B427", hold) ||
            !value(th, page, tattooclear::kHoldShow, "saved outfits: show func_29B370", hold)) return false;
    }
    g_ourHold = hold;
    if (save ? !(shown & kSaveBit) || ((enabled & kSaveBit) != 0) != on || f32(d + 0x94) != save : g_ourSave && (shown & kSaveBit) && f32(d + 0x94) == g_ourSave) {
        if ((save && !value(th, page, kFnSaveText, "saved outfits: text func_29B329", save)) || !value(th, page, kFnSaveOn, "saved outfits: enable func_29B272", save != 0 && on) ||
            !value(th, page, kFnSaveShow, "saved outfits: show func_29B1BB", save != 0)) return false;
    }
    g_ourSave = save;
    return true;
}
bool settled() { return ws::now() - g_changedAt >= kSettleMs; }

bool follow(uint64_t th, Page page, const View& v, int row) {
    Follow& o = g_follow;
    if (!o.hash) return true;
    int want = -1;
    for (int r = 0; r < v.n; ++r) if (const Slot* s = v.at(r)) if (s->hash == o.hash && s->filled()) want = r;
    if (row == want || row != o.from || o.tries >= kTries || ws::now() - o.since > kFollowMs) return o.hash = 0, true;
    const Parts p = partsOf(page());
    const uint64_t list = p.data ? f64(p.data + 0x110) : 0;
    if (want < 0 || !list || !f64(list + 0x38) || !f32(p.data + 0xE8) || (f32(p.page + 0x48) & (kBusy | kDeaf))) return true;
    if (!sharedStarts(kFnRows) || !sharedStarts(kFnFocus)) return o.hash = 0, true;
    ++o.tries;
    uint64_t r[4] = {};
    const uint64_t a[3] = {p.data, 0, uint64_t(want)};
    if (!pagecall::call(th, pagecall::shared(), kFnRows, "saved outfits: to the new one func_6BD058", a, 3, r, 0, true)) return false;
    const uint64_t b[2] = {page(), uint64_t(want)};
    return !b[0] || pagecall::call(th, pagecall::shared(), kFnFocus, "saved outfits: to the new one func_90FFBA", b, 2, r, 0, true);
}
bool look(uint64_t th, Page page, const View& v, int row) {
    const Parts p = partsOf(page());
    if (!p.preview || !f64(p.preview + 0x88)) return true;
    if (f64(p.page + 0x40) || f32(p.scene + 0x30) != v.who || (f32(p.page + 0x48) & (kBusy | kDeaf))) return g_shown.on = false, true;
    const Slot* s = v.at(row);
    const uint32_t want = s && s->filled() && !s->worn ? s->hash : 0;
    const int now = int(f32(p.preview + 0x60));
    if (g_shown.on && g_shown.want == want && g_shown.row == row) {
        if (now == g_shown.look || g_shown.tries >= kTries || ws::now() - g_shown.at < kRetryMs) return true;
    } else g_shown.tries = 0;
    const uint32_t fn = want ? kFnShow : kFnWornLook;
    if (!sharedStarts(fn)) {
        if (!g_shown.tries) ws::log("saved outfits: func_%06X is not as expected: the character keeps its look", fn);
        return g_shown = {want, row, now, kTries, ws::now(), true}, true;
    }
    if (want && !live(v.who, want).same(*s)) return g_look = true, true;
    const uint64_t c[3] = {p.scene, want, 0};
    uint64_t r[4] = {};
    if (!pagecall::call(th, pagecall::shared(), fn, want ? "saved outfits: show func_80E187" : "saved outfits: worn look func_80E22A", c, want ? 3 : 2, r, 1, true)) return false;
    const Parts q = partsOf(page());
    if (!g_shown.tries) ws::detail("saved outfits: row %d: %s %08X: %s", row + 1, want ? "outfit" : "what is worn", want, r[0] ? "shown" : "the game answered NOTHING");
    g_shown = {want, row, q.preview ? int(f32(q.preview + 0x60)) : -1, g_shown.tries + 1, ws::now(), true};
    return true;
}
bool act(uint64_t th, Page page, const View& v, int row, Act a) {
    const Parts p = partsOf(page());
    int at = v.to[row];
    if (a == Act::kSave) at = firstEmpty(v.place, v.places);
    if (at < 0) return a != Act::kSave || (ws::log("saved outfits: save: no place is free: nothing done"), true);
    const Slot& s = v.place[at];
    const Slot now = live(v.who, s.hash);
    const uint64_t items = a == Act::kDelete ? itemsOf(p.page) : 0;
    Facts f;
    f.page = p.page != 0, f.looks = p.preview != 0, f.service = p.service != 0;
    f.code = a == Act::kWear ? modesStart(kFnWear) : a == Act::kSave ? modesStart(kFnSave) && sharedStarts(kFnNumber) : sharedStarts(kFnDelete);
    f.partner = p.page && f64(p.page + 0x40) != 0;
    f.pageWho = p.scene ? f32(p.scene + 0x30) : 0, f.who = v.who;
    f.state = p.page ? f32(p.page + 0x48) : 0;
    f.filled = now.filled(), f.same = now.same(s);
    f.strips = v.strips, f.owned = v.owned, f.saved = v.saved, f.settled = settled(), f.items = items != 0;
    const char* what = a == Act::kWear ? "put on" : a == Act::kSave ? "save" : "delete";
    if (const char* why = refusal(a, f)) return ws::log("saved outfits: %s, place %d (%08X): REFUSED: %s (state %X)", what, at + 1, s.hash, why, f.state), g_look = true, true;
    uint64_t r[4] = {};
    if (a == Act::kWear) {
        if (s.worn) return ws::log("saved outfits: place %d is worn already: nothing done", at + 1), true;
        if (!poke<uint32_t>(p.page + 0x48, f.state | 1)) return true;
        const uint64_t c[5] = {p.service, v.who, s.hash, 0, 1};
        if (!pagecall::call(th, scriptcode::gamemodes(), kFnWear, "saved outfits: put on gamemodes func_27E328", c, 5, r, 0)) return false;
        ws::log("saved outfits: put on place %d (%08X), %d pieces", at + 1, s.hash, s.pieces);
        return g_shown.on = false, true;
    }
    g_actAt = ws::now();
    if (a == Act::kSave) {
        const uint64_t c[3] = {p.service, v.who, s.hash};
        if (!pagecall::call(th, scriptcode::gamemodes(), kFnSave, "saved outfits: save gamemodes func_24CB7A", c, 3, r, 0)) return false;
        const Slot got = live(v.who, s.hash);
        if (!got.filled()) return ws::log("saved outfits: save, place %d (%08X): the game did not save it", at + 1, s.hash), g_refused = "The outfit wasn't saved", g_look = true, true;
        const uint64_t n[2] = {v.who, kOutfit};
        if (!pagecall::call(th, pagecall::shared(), kFnNumber, "saved outfits: number func_0BF2A7", n, 2, r, 1)) return false;
        const uint32_t number = uint32_t(r[0]) < uint32_t(kMost) ? uint32_t(r[0]) : uint32_t(at);
        native(kSetNumber, v.who, s.hash, number);
        native(kSetName, v.who, s.hash, kOutfit);
        ws::log("saved outfits: saved into place %d (%08X): %d pieces, \"Outfit %u\"", at + 1, s.hash, got.pieces, number + 1);
        g_follow = {s.hash, row, 0, ws::now()};
    } else {
        const uint64_t c[3] = {items, s.item, s.hash};
        if (!pagecall::call(th, pagecall::shared(), kFnDelete, "saved outfits: delete func_76BED7", c, 3, r, 0)) return false;
        ws::log("saved outfits: deleted place %d (%08X), it had %d pieces%s", at + 1, s.hash, s.pieces, live(v.who, s.hash).filled() ? ": STILL FILLED" : "");
    }
    g_shown.on = false;
    return g_look = true, true;
}
}

bool here() { return g_here.load(std::memory_order_acquire); }
void* text(uint32_t name) { return isText(name) ? g_texts[name & 4095].load(std::memory_order_acquire) : nullptr; }
bool taken(uint32_t button) {
    if (!g_run || !here()) return false;
    static const uint32_t back = ws::joaat("Backward"), exit = ws::joaat("exit");
    const Do d = savedrule::button(button, back, exit);
    if (d == Do::kLeave) return false;
    g_button = button;
    g_pressRow = g_focus.load();
    if (d == Do::kHold) g_held = true;
    if (d == Do::kPress) g_pressed = true;
    return true;
}

void tick(bool up, const Ped& who) {
    if (up && !g_up) {
        g_up = true;
        g_told = g_run = false;
        g_list.clear(), g_clothes.clear();
        g_bodySum = g_lookAt = g_listAt = 0;
        g_pressed = g_held = false;
        g_said = g_saidLooks = 0;
        g_hooked = cfg::savedOutfits && tattooclear::rows(true);
        if (cfg::savedOutfits && !g_hooked) ws::log("saved outfits: off for this visit: the screen's hooks are not on");
    } else if (!up && g_up) {
        g_up = g_run = g_here = false;
        g_focus = -1;
        if (g_hooked) tattooclear::rows(false);
        g_hooked = false;
    }
    if (!g_up || !g_hooked) return;
    const uint64_t t = ws::now();
    const uint32_t lead = leadOf(who);
    if (!lead) return void(g_run = false);
    if (t - g_listAt >= kListMs) g_listAt = t, readPlaces(lead);
    if (g_list.empty()) return void(g_run = false);
    if (g_look.exchange(false) || t - g_lookAt >= kLookMs) g_lookAt = t, wearing(who), publish(lead), g_run = true;
    if (const char* why = g_refused.exchange(nullptr)) ws::notify("%s", why);
    const bool pressed = g_pressed.exchange(false), held = g_held.exchange(false);
    const int row = g_pressRow;
    if ((!pressed && !held) || row < 0) return;
    std::lock_guard<std::mutex> l(g_lock);
    if (row >= g_view.n) return;
    const bool filled = g_view.filled(row);
    ws::log("saved outfits: %s pressed (%08X) on row %d (%s)", !g_button ? "Select" : g_button == kSelectButton ? "the page's Select" : g_button == kSaveButton ? "Save" : held ? "Delete" : "a button", g_button.load(), row + 1, filled ? "filled" : g_view.at(row) ? "empty" : "current outfit");
    if (held && !filled) return ws::log("saved outfits: held where nothing is saved: nothing done");
    if (!held && filled && !wears(g_button)) return ws::log("saved outfits: this button does nothing on a saved outfit");
    g_ask = {true, held ? Act::kDelete : filled ? Act::kWear : Act::kSave, t, g_view.item[row]};
}

bool leave(uint64_t th, Page page) {
    g_here = false;
    g_shown = {};
    g_oddPanel = false;
    g_saidRow = -1;
    g_saidLook = 0;
    g_follow = {};
    if (!g_ourHold && !g_ourSave) return true;
    const bool ok = prompts(th, page, false, 0, false);
    g_ourHold = false, g_ourSave = 0;
    return ok;
}
bool step(uint64_t th, Page page) {
    if (!g_run) return leave(th, page);
    const Parts p = partsOf(page());
    if (!p.page || !p.scene || (f32(p.page + 0x48) & 64)) return leave(th, page);
    View v;
    Ask ask;
    {
        std::lock_guard<std::mutex> l(g_lock);
        v = g_view, ask = g_ask;
        g_ask.asked = false;
    }
    if (f32(p.page + 0x48) & kBusy) g_changedAt = ws::now();
    const uint32_t focus = f32(p.scene + 0x8C);
    int row = -1;
    for (int r = 0; r < v.n; ++r) if (v.item[r] == focus) row = r;
    g_focus = row;
    if (row < 0) return leave(th, page);
    g_here = true;
    sayRow(p, v, row);
    if (g_follow.hash) {
        if (!follow(th, page, v, row)) return false;
        const Parts q = partsOf(page());
        if (!q.scene) return true;
        sayLook(paint(q, v, row), row);
        if (f32(q.scene + 0x8C) != focus) return true;
    } else sayLook(paint(p, v, row), row);
    if (ask.asked && ask.item != v.item[row]) ws::log("saved outfits: the focus went on to row %d before the press was done: nothing done", row + 1);
    else if (ask.asked && ws::now() - ask.at < kActMs) {
        const bool filled = v.filled(row);
        if (filled == (ask.act != Act::kSave)) return act(th, page, v, row, ask.act);
    }
    const bool filled = v.filled(row);
    beside(partsOf(page()), v, row);
    return prompts(th, page, filled, filled ? 0 : v.at(row) ? kSaveNow : kSave, v.canSave() && settled()) && look(th, page, v, row);
}
}
