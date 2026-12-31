// Wardrobe Studio, our own tattoo page: hold one button to take off all tattoos. All rights reserved.
#include "tattooclear.h"

#include <atomic>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

#include "third_party/minhook/include/MinHook.h"
#include "overhook.h"
#include "config.h"
#include "savedoutfits.h"
#include "tattoofree.h"
#include "tattooreplace.h"

namespace tattooclear {
namespace {
constexpr uint32_t kSend = 0x1B96760, kApp = 0x4CE02008  , kButton = 0xB841988C  , kHold = 0xE3EC0718  ;
constexpr uint8_t kSendGame[] = {0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x55, 0x53, 0x48, 0x81, 0xEC, 0x78, 0x01, 0x00, 0x00};
constexpr uint32_t kFnPaint = 0x8938BB  ;
constexpr uint32_t kFnShow = 0x29B370  , kFnEnable = 0x29B427  , kFnLabel = 0x29B4DE  ;
constexpr uint64_t kPage = 0x3B9D58F382012AC7ull, kData = 0x771440327E34A1B2ull;

constexpr uint32_t kBit = 16384  , kWaiting = 1;
constexpr uint32_t kPlain = 0x69E7F78F;
constexpr int kPerFrame = 120;
constexpr uint32_t kAction = 0xD596CFB0;
constexpr uint64_t kWaitMs = 1500;

using Send = uint64_t (*)(void*, uint32_t, const uint32_t*);
Send g_send = nullptr;
overhook::Slot g_hook{kSend, "tattoo remove all: the screen's events"};

constexpr uint32_t kLookup = 0x37580D0, kPlainText = 0x6501A20  , kRemovePrice = 0xB73F6E5A  ;
constexpr uint8_t kLookupGame[] = {0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xEC, 0x78};
using Lookup = void* (*)(void*, uint32_t, bool, void*);
struct Text { uint64_t vtable; const char* words; char room[120]; };
Lookup g_lookup = nullptr;
overhook::Slot g_textHook{kLookup, "tattoo remove all: the button's text"};

constexpr int kTexts = 2;
Text* g_text = nullptr;
uint32_t g_names[kTexts] = {};
std::atomic<bool> g_textOn{false};

constexpr uint32_t kTabVehicle = 0x155A962C  , kTabItems = 0xBDC31176  , kClothes = 0x4C03F177  ;
std::atomic<bool> g_wheelWord{false}, g_wheelThree{false};

constexpr struct { uint32_t label, instead[2]; } kPageWords[] = {{0xA3097A81  , {0x4131C710, 0x8188B95F}}, {0x5F01CF25  , {}}, {0x7D7B3861  , {}}, {0xACF61FA2  , {}}, {0x80123D93  , {}},
                                                                    {0xE102A664  , {0x11B8A945}}, {0xFD7A7828  , {}}, {0x9278A4D0  , {}}};
std::atomic<unsigned> g_tabAsked{0}, g_itemsAsked{0};
int g_textNow = 0, g_textFor = -1;
std::atomic<bool> g_open{false}, g_event{false};
std::atomic<int> g_worn{0};
std::atomic<uint32_t> g_label{0};
std::atomic<bool> g_done{false};
std::atomic<uint64_t> g_marked{0};
std::atomic<uint32_t> g_otherButton{0};
bool g_off = true;
std::atomic<bool> g_shown{false};
uint64_t g_heldSince = 0;
int g_at = 0, g_count = 0;

constexpr uint32_t kService = 0xEB9BFDE4, kFee = 0x039094F0  , kReason = 0x05A6C39D  , kAllMoney = 0x8DDD3E99  ,
                   kCash = 0x7C407083;
constexpr uint32_t kFnCan = 0x5FDFD9  , kFnMoney = 0x00FB15  ,
                   kFnPay = 0x96D489  ;
constexpr uint64_t kCashier = 0xBB63CC8B863F88E8ull, kState = 0x370F26D5ED02CF31ull  ;
constexpr uint64_t kPayMs = 3000, kLostMs = 500, kLookMs = 3000;
enum Pay : int { kNone, kAsked, kSent, kLost, kPaid, kRefused };
std::atomic<int> g_pay{kNone};
std::vector<uint32_t> g_list;
int g_each = 0;
std::atomic<uint32_t> g_inventory{0}, g_transaction{0};
std::atomic<uint64_t> g_paidAt{0}, g_askedAt{0};
std::atomic<bool> g_canPay{false};
std::atomic<int> g_shownFor{-1};
int g_before = 0, g_canFor = -1;
bool g_fresh = false;
bool g_studio = false;
uint64_t g_lookAt = 0;

std::atomic<Listener> g_listener{nullptr};
std::atomic<bool> g_rows{false};
void say(const char* line) { ws::log("%s", line); }
uint64_t onSend(void* all, uint32_t app, const uint32_t* m) {
    if (const Listener to = g_listener; to && m) to(app, m);
    if (app == kApp && g_rows && m && m[0] == kButton && savedoutfits::taken(m[2])) return 0;
    if (app == kApp && g_open && m && m[0] == kButton) {
        if (m[2] == kHold) return g_event = true, 0;
        g_otherButton = m[2];
    }
    return perf::game(perf::kHookPageSend, g_send, all, app, m);
}
void* onLookup(void* selector, uint32_t label, bool raw, void* more) {
    if (void* row = savedoutfits::text(label)) return row;
    const bool wheel = g_wheelWord.load(std::memory_order_acquire);
    if (label == kTabItems) {
        g_itemsAsked.fetch_add(1, std::memory_order_relaxed);
        if (wheel && g_wheelThree.load(std::memory_order_acquire)) label = kClothes;
    } else if (label == kTabVehicle && wheel) label = kTabItems, g_tabAsked.fetch_add(1, std::memory_order_relaxed);
    void* game = perf::game(perf::kHookLabel, g_lookup, selector, label, raw, more);
    if (!game && wheel)
        for (const auto& w : kPageWords)
            if (w.label == label) {
                for (const uint32_t other : {w.instead[0], w.instead[1], kClothes})
                    if (other && !game) game = perf::game(perf::kHookLabel, g_lookup, selector, other, raw, more);
                break;
            }
    if (label && g_textOn.load(std::memory_order_acquire))
        for (int i = 0; i < kTexts; ++i)
            if (label == g_names[i]) return g_text + i;
    return game;
}
bool hook(overhook::Slot& s, bool on) {
    const bool queued = overhook::queue(s, on, say);
    if (queued && MH_ApplyQueued() != MH_OK) return false;
    if (queued) overhook::queued(s, on);
    return !on || overhook::works(s);
}

std::string words(int tattoos) {
    std::string cash = ws::fmt("%d", g_each * tattoos);
    for (int at = int(cash.size()) - 3; at > 0; at -= 3) cash.insert(size_t(at), ",");
    cash.insert(0, "$");
    const char* t = tattooreplace::words(kRemovePrice);
    std::string s = t ? t : "";
    const size_t at = s.find("~1$~");
    if (at == std::string::npos || s.size() > 100) return "Remove All Tattoos (" + cash + ")";
    s.replace(at, 4, cash);
    if (s.rfind("Remove Tattoo ", 0) == 0) s.replace(0, 14, "Remove All Tattoos ");
    return s;
}
void write(int tattoos) {
    const int next = (g_textNow + 1) % kTexts;
    snprintf(g_text[next].room, sizeof g_text[next].room, "%s", words(tattoos).c_str());
    g_textNow = next;
    g_textFor = tattoos;
    g_label = g_names[next];
}
bool lookupHook() {
    uint8_t* base = reinterpret_cast<uint8_t*>(getGameBase());
    if (!base) return false;
    g_textHook.fn = base + kLookup;
    __try {
        if (memcmp(g_textHook.fn, kLookupGame, sizeof kLookupGame) != 0 && !overhook::jumps(g_textHook.fn)) return false;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
    const MH_STATUS st = MH_Initialize();
    if (st != MH_OK && st != MH_ERROR_ALREADY_INITIALIZED) return false;
    if (!overhook::works(g_textHook) && !overhook::make(g_textHook, reinterpret_cast<void*>(perf::hooked<perf::kHookLabel, &onLookup>), &g_lookup, true, say)) return false;
    return hook(g_textHook, true);
}
bool sendOff() { return g_rows || hook(g_hook, false); }
void textOff() {
    if (g_textHook.created && !g_wheelWord && !g_rows) hook(g_textHook, false);
}
bool ownText() {
    uint8_t* base = reinterpret_cast<uint8_t*>(getGameBase());
    if (!g_text) g_text = static_cast<Text*>(HeapAlloc(GetProcessHeap(), HEAP_ZERO_MEMORY, sizeof(Text) * kTexts));
    if (!g_text) return false;
    for (int i = 0; i < kTexts; ++i) {
        g_text[i].vtable = reinterpret_cast<uint64_t>(base) + kPlainText;
        g_text[i].words = g_text[i].room;
        g_names[i] = ws::joaat(i ? "ws_tattoo_remove_all_b" : "ws_tattoo_remove_all_a");
    }
    if (!lookupHook()) return false;
    write(1);
    g_textOn.store(true, std::memory_order_release);
    return true;
}
const char* prepare() {
    if (!getGameBase()) return "no game";
    g_hook.fn = reinterpret_cast<uint8_t*>(getGameBase()) + kSend;
    __try {
        if (memcmp(g_hook.fn, kSendGame, sizeof kSendGame) != 0 && !overhook::jumps(g_hook.fn)) return "the game's code is not as expected";
    } __except (EXCEPTION_EXECUTE_HANDLER) { return "the game's code cannot be read"; }
    const MH_STATUS st = MH_Initialize();
    if (st != MH_OK && st != MH_ERROR_ALREADY_INITIALIZED) return "MinHook did not start";
    if (!overhook::works(g_hook) && !overhook::make(g_hook, reinterpret_cast<void*>(perf::hooked<perf::kHookPageSend, &onSend>), &g_send, true, say)) return "the function could not be hooked";
    return hook(g_hook, true) ? nullptr : "the hook did not go on";
}
uint64_t pageOf(const pagecall::Found& page) {
    const uint64_t c = pagecall::object(page), menu = c ? pagecall::f64(c + 0x78) : 0, p = menu ? pagecall::f64(menu + 0x48) : 0;
    return pagecall::typeHash(p) == kPage ? p : 0;
}
uint64_t dataOf(const pagecall::Found& page) {
    const uint64_t p = pageOf(page), d = p ? pagecall::f64(p + 0x40) : 0;
    return pagecall::typeHash(d) == kData ? d : 0;
}
bool put(uint64_t at, uint32_t v) {
    __try { *reinterpret_cast<uint32_t*>(at) = v; return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
bool set(uint64_t th, const pagecall::Found& page, uint32_t fn, const char* what, uint64_t v) {
    const uint64_t a[2] = {dataOf(page), v};
    uint64_t r[4] = {};
    return a[0] && pagecall::call(th, pagecall::shared(), fn, what, a, 2, r, 0, true);
}
bool button(uint64_t th, const pagecall::Found& page, bool on) {
    if (on && !set(th, page, kFnLabel, "tattoo remove all: text func_29B03A", g_label)) return false;
    return set(th, page, kFnEnable, "tattoo remove all: enable func_29AECC", on && (!g_each || g_canPay)) && set(th, page, kFnShow, "tattoo remove all: show func_29AF83", on);
}

bool money(uint64_t th, const pagecall::Found& page, int* out) {
    const uint64_t s = tattooreplace::service(page, kCashier), who = s ? pagecall::f64(s + 8) : 0;
    const uint64_t a[6] = {who, kCash, 1, 0xFFFFFFFFull, kAllMoney, 1};
    uint64_t r[4] = {};
    if (!who || !pagecall::call(th, pagecall::shared(), kFnMoney, "tattoo remove all: money func_00FB15", a, 6, r, 1, true)) return false;
    *out = int(uint32_t(r[0]));
    return true;
}

int can(uint64_t th, const pagecall::Found& page, int count) {
    const uint64_t s = tattooreplace::service(page, kCashier), who = s ? pagecall::f64(s + 8) : 0;
    if (!who || count < 1) return who ? 0 : -1;
    uint64_t state = 0, r[4] = {};
    const uint64_t a[8] = {who, kService, reinterpret_cast<uint64_t>(&state), uint64_t(count), kFee, 1, kAllMoney, 0};
    if (!pagecall::call(th, pagecall::shared(), kFnCan, "tattoo remove all: can pay? func_5FDFD9", a, 8, r, 1, true)) return -1;
    return uint32_t(state) == 6 ? 1 : 0;
}
void refuse(const char* why) {
    ws::log("tattoo remove all: NOT paid, nothing taken off: %s", why);
    g_pay = kRefused;
}

void later(const pagecall::Found& page, const char* why) {
    if (!pagecall::moved(page) || ws::now() - g_askedAt > kPayMs) refuse(why);
}
void pay(uint64_t th, const pagecall::Found& page) {
    const int count = int(g_list.size());
    if (can(th, page, count) != 1) return later(page, "the game says it cannot be paid");
    if (!money(th, page, &g_before)) return later(page, "the money could not be read");
    const uint64_t s = tattooreplace::service(page, kCashier);
    if (!s) return later(page, "the game's cashier is not there");
    const uint64_t a[14] = {s, kService, uint64_t(count), kFee, kReason, 0, 1, 0, 1, 1, kAllMoney, 5, 0, 0};
    uint64_t r[4] = {};
    g_paidAt = ws::now();
    if (!pagecall::call(th, pagecall::shared(), kFnPay, "tattoo remove all: pay func_96D489", a, 14, r, 1)) {
        ws::log("tattoo remove all: the payment call failed, the money tells whether it was paid");
        g_pay = kLost;
        return;
    }

    const uint64_t list = r[0] ? pagecall::f64(r[0] + 8) : 0, items = list ? pagecall::f64(list + 8) : 0, one = items ? pagecall::f64(items + 0x28) : 0;
    const uint32_t made = list ? pagecall::f32(list + 0x10) : 0;
    g_inventory = made && one ? pagecall::f32(one + 0x10) : 0;
    g_transaction = made && one ? pagecall::f32(one + 0x14) : 0;
    ws::log("tattoo remove all: paying $%d for %d tattoos, $%d in hand: %u transaction(s), number %08X", g_each * count, count, g_before, made, g_transaction.load());
    if (!made) return refuse("the game made no transaction");
    mark(page);
    g_pay = g_transaction ? kSent : kLost;
}

void lost(uint64_t th, const pagecall::Found& page) {
    int now = 0;
    if (ws::now() - g_paidAt < kLostMs) return;
    const bool read = money(th, page, &now);
    if (!read && pagecall::moved(page)) return;
    if (read && g_before - now >= g_each * int(g_list.size())) {
        ws::log("tattoo remove all: the money went from $%d to $%d: paid", g_before, now);
        g_pay = kPaid;
    } else if (ws::now() - g_paidAt > kPayMs) {
        refuse(read ? "the money is still there" : "no answer from the game in time");
    }
}

void watch(bool stands) {
    const int now = g_pay;
    if (now == kSent) {
        const uint32_t state = vh::invoke<uint32_t>(kState, g_inventory.load(), g_transaction.load());
        if (state == 5) {
            ws::log("tattoo remove all: paid after %llu ms", (unsigned long long)(ws::now() - g_paidAt));
            g_pay = kPaid;
        } else if (state == 6) {
            refuse("the game refused the payment");
        } else if (ws::now() - g_paidAt > (state ? kPayMs : kLostMs)) {
            g_pay = kLost;
        }
    }
    if (g_pay == kPaid) {
        if (stands && tattooreplace::takeAll(g_list)) {
            ws::log("tattoo remove all: taking %zu off", g_list.size());
            g_pay = kNone;
        } else if (ws::now() - g_paidAt > 3 * kPayMs) {
            ws::log("tattoo remove all: PAID, but the tattoos could not be taken off");
            ws::notify("Your tattoos couldn't be removed. Load your last save to get your money back");
            g_pay = kNone;
        }
    }
    if (g_pay == kRefused) {
        ws::notify("The payment didn't go through. No tattoos were removed");
        g_pay = kNone;
    }
}
}

bool borrow(const char* text) {
    if (!g_off) return false;
    if (const char* why = prepare()) return sendOff(), ws::log("hold button: %s", why), false;
    if (!ownText()) return sendOff(), ws::log("hold button: its text could not be shown"), false;
    const int next = (g_textNow + 1) % kTexts;
    snprintf(g_text[next].room, sizeof g_text[next].room, "%s", text);
    g_textNow = next;
    g_label = g_names[next];
    g_event = false;
    g_open = true;
    return true;
}
bool listen(Listener to) {
    if (!to) {
        if (g_listener.exchange(nullptr) && g_off && !g_open && !sendOff()) ws::log("salon press: the hook did not come off, it only passes calls on");
        return false;
    }
    if (!g_off || g_open) return false;
    if (const char* why = prepare()) return sendOff(), ws::log("salon press: %s", why), false;
    g_listener = to;
    return true;
}
bool wheelWord(bool on) {
    if (on && !(g_wheelWord && overhook::works(g_textHook))) g_wheelWord = lookupHook();
    else if (!on && g_wheelWord.exchange(false) && !g_textOn) textOff();
    return g_wheelWord;
}
void wheelThree(bool three) { g_wheelThree.store(three, std::memory_order_release); }
unsigned wheelWordAsked(bool items) { return items ? g_itemsAsked : g_tabAsked; }
bool rows(bool on) {
    if (on) {
        if (!g_off) return false;
        const char* why = prepare();
        if (!why && !lookupHook()) why = "its words could not be shown";
        if (why) {
            g_rows = false;
            if (!g_open && !g_listener) sendOff();
            return ws::log("saved outfits: %s", why), false;
        }
        return g_rows = true;
    }
    if (!g_rows.exchange(false)) return false;
    if (!g_textOn) textOff();
    if (!g_open && !g_listener && !sendOff()) ws::log("saved outfits: the hook did not come off, it only passes calls on");
    return false;
}
bool held() { return g_event.exchange(false); }
uint32_t label() { return g_label; }
void giveBack() {
    g_open = g_event = false;
    g_textOn = false;
    textOff();
    if (!sendOff()) ws::log("hold button: the hook did not come off, it only passes calls on");
}
void begin(bool studio) {
    g_off = true;
    g_studio = studio;
    g_fresh = false;
    g_open = g_event = false;
    g_heldSince = ws::now();
    g_worn = g_at = g_count = 0;
    g_marked = 0;
    g_otherButton = 0;
    if (!cfg::tattooReplace || !tattooreplace::count()) return ws::detail("tattoo remove all: off (tattoo_replace = 0, or no tattoo table)");
    g_each = studio ? tattoofree::studio() : tattoofree::price();
    g_pay = kNone;
    g_canPay = false;
    g_canFor = -1;
    g_textFor = -1;
    if (g_each < 0) return ws::log("tattoo remove all: no button, the price of taking a tattoo off could not be read");
    if (const char* why = prepare()) {
        sendOff();
        return ws::log("tattoo remove all: no button, %s", why);
    }
    const bool own = ownText();
    if (!own && g_each) {
        sendOff();
        return ws::log("tattoo remove all: no button, its price could not be shown");
    }
    if (!own) g_label = kPlain;
    g_off = false;
    g_open = true;
    ws::log("tattoo remove all: ready, $%d a tattoo, the button's text is %s", g_each, own ? g_text[g_textNow].room : "the game's \"Remove\"");
}
void tick(bool stands) {
    if (g_off) return;
    if (const uint32_t b = g_otherButton.exchange(0)) ws::detail("tattoo remove all: button %08X goes to the page", b);
    bool byAction = false;
    for (const int pad : {0, 2}) byAction |= vh::invoke<float>(0xACD84A9C13C36472ull, pad, kAction) > 0.5f;
    const bool event = g_event.exchange(false);
    if (event) ws::log("tattoo remove all: the screen's own event came, held for %llu ms", (unsigned long long)(g_heldSince ? ws::now() - g_heldSince : 0));
    if (byAction && !g_heldSince) {
        g_heldSince = ws::now();
        ws::log("tattoo remove all: key down (button %s)", g_shown ? "shown" : "NOT shown");
    } else if (!byAction && g_heldSince) {
        ws::log("tattoo remove all: key up after %llu ms", (unsigned long long)(ws::now() - g_heldSince));
        g_heldSince = 0;
    }
    if (g_pay != kNone) watch(stands);
    if (event) {
        std::vector<uint32_t> all;
        for (int i = 0; i < tattooreplace::count(); ++i)
            if (tattooreplace::wears(tattooreplace::id(i))) all.push_back(tattooreplace::id(i));
        if (!g_each) {
            const bool go = stands && !all.empty() && tattooreplace::takeAll(all);
            ws::log("tattoo remove all: button held, %zu worn: %s", all.size(), go ? "taking them off" : "nothing done");
        } else {
            const bool go = stands && !all.empty() && g_pay == kNone && g_canPay && int(all.size()) == g_shownFor && tattooreplace::canTake();
            ws::log("tattoo remove all: button held, %zu worn, the price is for %d: %s", all.size(), g_shownFor.load(), go ? "paying" : "nothing done");
            if (go) {
                g_list = all;
                g_askedAt = ws::now();
                g_pay = kAsked;
            }
        }
    }
    for (int n = 0; n < kPerFrame; ++n) {
        if (tattooreplace::wears(tattooreplace::id(g_at))) ++g_count;
        if (++g_at < tattooreplace::count()) continue;
        if (g_worn != g_count) (g_studio ? ws::log : ws::detail)("tattoo remove all: %d worn", g_count);
        g_worn = g_count;
        g_at = g_count = 0;
        break;
    }
}
void step(uint64_t th, const pagecall::Found& page, bool stands) {
    if (pagecall::moved(page)) return;
    if (!g_marked) g_done = false;
    if (const uint64_t since = g_marked) {
        const uint64_t p = pageOf(page);
        const uint32_t bits = p ? pagecall::f32(p + 0x78) : 0;
        if (!(bits & kWaiting)) {
            g_marked = 0;
            ws::detail("tattoo remove all: the page painted itself again after %llu ms", (unsigned long long)(ws::now() - since));
        } else if (g_done) {

            g_marked = 0;
            if (!pagecall::f32(p + 0x98)) put(p + 0x98, 0x7FFFFFFF);
            const bool dropped = tattooreplace::dropLooks(th, page, false);
            const uint64_t again = pageOf(page);
            if (!again) return void(g_marked = since);
            const uint64_t a[2] = {again, 0};
            uint64_t r[4] = {};
            const bool ok = pagecall::call(th, pagecall::shared(), kFnPaint, "tattoo remove all: paint func_8938BB", a, 2, r, 0, true);
            ws::log("tattoo remove all: the bodies made ahead %s; the page %s", dropped ? "are thrown away" : "could NOT be thrown away", ok ? "painted itself at once" : "could NOT be painted: the call failed");
            if (const uint64_t q = ok ? 0 : pageOf(page)) put(q + 0x78, pagecall::f32(q + 0x78) & ~kWaiting);
        } else if (ws::now() - since > kWaitMs) {
            g_marked = 0;
            put(p + 0x78, bits & ~kWaiting);
            tattooreplace::stale();
            ws::log("tattoo remove all: the page did not paint itself again in time: it takes buttons again");
        }
    }
    if (g_off && !g_shown) return;
    if (g_pay == kAsked) {
        g_shownFor = -1;
        pay(th, page);
    } else if (g_pay == kLost) {
        lost(th, page);
    }
    const bool want = !g_off && stands && g_worn > 0 && !tattooreplace::takingAll() && g_pay == kNone;
    if (want && g_each) {
        const int n = g_worn;
        if (n != g_canFor || ws::now() - g_lookAt > kLookMs) {
            const int ok = can(th, page, n);
            g_lookAt = ws::now();
            g_canFor = n;
            if (ok < 0) return;
            if (g_canPay.exchange(ok == 1) != (ok == 1)) g_fresh = true, ws::log("tattoo remove all: $%d for %d can %sbe paid", g_each * n, n, ok ? "" : "NOT ");
        }
        if (n != g_textFor) write(n), g_fresh = true;
    }
    const uint64_t d = dataOf(page);
    if (!d) return;
    const bool have = (pagecall::f32(d + 0xC) & kBit) != 0;
    if (want == have && !(have && g_shown && g_fresh)) {
        if (have && g_shown && want) g_shownFor = g_textFor;
        return void(g_shown = have);
    }
    if (!want && !g_shown) return;
    if (!button(th, page, want)) {
        if (pagecall::moved(page)) return void((g_shown = g_shown || want, g_fresh = true));
        ws::log("tattoo remove all: the button could not be %s", want ? "shown" : "hidden");
        g_off = true;
        g_shown = false;
        return;
    }
    g_shown = want;
    g_fresh = false;
    g_shownFor = want ? g_textFor : -1;
    (g_studio ? ws::log : ws::detail)("tattoo remove all: button %s", want ? "shown" : "hidden");
}
void mark(const pagecall::Found& page) {
    const uint64_t p = pageOf(page);
    if (p && put(p + 0x78, pagecall::f32(p + 0x78) | kWaiting)) g_done = false, g_marked = ws::now();
}
void finished() { g_done = true; }
void end() {
    g_open = g_event = false;
    g_off = true;
    g_marked = 0;
    if (g_shown) ws::log("tattoo remove all: the page went with the button still shown");
    g_shown = false;
    if (const int at = g_pay; at != kNone) {
        ws::log("tattoo remove all: the page went during a payment (step %d)", at);
        if (at == kSent || at == kLost || at == kPaid) ws::notify("Your tattoos couldn't be removed. Load your last save to get your money back");
    }
    g_pay = kNone;
    g_shownFor = -1;
    g_textOn = false;
    textOff();
    if (!sendOff()) ws::log("tattoo remove all: the hook did not come off, it only passes calls on");
}
void unload() {
    g_listener = nullptr;
    g_wheelWord = false;
    g_rows = false;
    end();
    if (g_textHook.created && overhook::covered(g_textHook)) {
        overhook::g_keep = true;
        overhook::passOn(g_textHook, reinterpret_cast<void*>(g_lookup));
    }
    if (!overhook::covered(g_hook)) return;
    overhook::g_keep = true;
    const bool on = overhook::passOn(g_hook, reinterpret_cast<void*>(g_send));
    ws::log("%s: unload: another mod is hooked on top: %s", g_hook.name, on ? "its calls go on to the game" : "it could NOT be led past ours");
}
}
