// Wardrobe Studio: the choice box. Rows, input, blocks and when it closes; ui.cpp draws it, choicelogic.h has the
// rules. All rights reserved.
#include "choicebox.h"

#include <vector>

#include "autoadd.h"
#include "choicelogic.h"
#include "config.h"
#include "nativeshop.h"
#include "studio.h"
#include "room.h"
#include "ui.h"

namespace choicebox {
Opener salon = nullptr;
Opener tattoo = nullptr;

namespace {
using namespace choicelogic;

void openWardrobe() {
    ws::log("choice box: opening the game's shop page");
    if (!autoadd::clothesLoaded()) {
        wchar_t off[4] = {};
        const bool modsOff = GetEnvironmentVariableW(L"LARP_NO_MODS", off, 4) == 1 && off[0] == L'1';
        ws::log("choice box: not opened: the game knows none of our clothes%s", modsOff ? " (LARP_NO_MODS=1)" : "");
        ws::notify(modsOff ? "Leonida Outfitters: Native mods is off. Turn it on in VODKA: Mods page." : "Leonida Outfitters: its clothes are not loaded. Run Install.bat again.");
        return;
    }
    studio::openShopFromPause();
}
void openSalon() {
    ws::log("choice box: Salon chosen (%s)", salon ? "opening" : "no opener in this build");
    if (salon) salon();
    else ws::notify("Leonida Outfitters: The salon isn't ready yet.");
}
void openTattoo() {
    ws::log("choice box: Tattoo Parlor chosen");
    if (tattoo) tattoo();
}

struct Row {
    ui::ChoiceRow look;
    void (*run)();
    bool (*shown)();
};
const Row kRows[] = {
    {{"Clothes", "Pieces and full outfits", "blip_capacity_clothing", 52.f}, openWardrobe, [] { return true; }},
    {{"Salon", "Hair, beard and make-up", "blip_store_barber", 44.f}, openSalon, [] { return true; }},
    {{"Tattoo Parlor", "Body ink", "blip_store_tattoo", 44.f}, openTattoo, [] { return tattoo != nullptr; }},
};

constexpr uint64_t SWITCHING = 0xAD6886E212DF34E0ull;
constexpr uint64_t FADED_OUT = 0x20D007B80AB8D37Full;
constexpr uint64_t CUTSCENE = 0x5729033625EDA6F2ull;
constexpr uint64_t DISABLE = 0xF863094301664992ull;
constexpr uint64_t NORMAL = 0xACD84A9C13C36472ull;
constexpr uint64_t ASK_CONTEXT = 0x57C08508BA6108A5ull;
constexpr uint64_t LAYER = 0xBB1B5FAE4489DB07ull;
bool yes(uint64_t cell) { return (cell & 0xFF) != 0; }

Ped g_ped;
World look() {
    World w;
    const Ped p = ws::me();
    w.exists = ws::exists(p);
    if (!w.exists) return w;
    w.otherPlayer = !(p == g_ped);
    w.dead = ENTITY::IS_ENTITY_DEAD(p);
    w.health = ENTITY::GET_ENTITY_HEALTH(p);
    w.switching = yes(vh::invoke<uint64_t>(SWITCHING));
    w.fadedOut = yes(vh::invoke<uint64_t>(FADED_OUT));
    w.cutscene = yes(vh::invoke<uint64_t>(CUTSCENE));
    return w;
}

bool gameInFront() {
    DWORD pid = 0;
    const HWND f = GetForegroundWindow();
    return f && GetWindowThreadProcessId(f, &pid) && pid == GetCurrentProcessId();
}
bool g_padLast = false;
Buttons g_kitPad;
bool g_keys = false;
Buttons read() {
    Buttons b;
    const auto key = uikitKeyDown();
    const auto k = [&](int vk) { return key && key(vk) != 0; };
    b.down[Up] = k(VK_UP) || k('W');
    b.down[Down] = k(VK_DOWN) || k('S');
    b.down[Select] = k(VK_RETURN) || k(VK_SPACE);
    b.down[Button::Back] = k(VK_BACK) || k(VK_ESCAPE) || k(VK_LCONTROL);
    g_keys = b.any();
    if (g_keys) g_padLast = false;
    g_kitPad = Buttons{};
    VhPadState pad{};
    if (getPadState(&pad)) {
        g_kitPad.down[Up] = (pad.buttons & 0x0001) || pad.ly > 20000;
        g_kitPad.down[Down] = (pad.buttons & 0x0002) || pad.ly < -20000;
        g_kitPad.down[Select] = pad.buttons & 0x1000;
        g_kitPad.down[Button::Back] = pad.buttons & 0x2000;
        if (!g_keys && g_kitPad.any()) g_padLast = true;
        for (int i = 0; i < kButtons; i++) b.down[i] |= g_kitPad.down[i];
    }
    return b;
}

Buttons readActions() {
    const auto on = [](uint32_t a) {
        for (const int pad : {0, 2})
            if (vh::invoke<float>(NORMAL, pad, a) > 0.5f) return true;
        return false;
    };
    Buttons b;
    b.down[Up] = on(ws::joaat("INPUT_GAME_MENU_UP")) || on(ws::joaat("INPUT_GAME_MENU_STICK_UP"));
    b.down[Down] = on(ws::joaat("INPUT_GAME_MENU_DOWN")) || on(ws::joaat("INPUT_GAME_MENU_STICK_DOWN"));
    b.down[Select] = on(ws::joaat("INPUT_GAME_MENU_ACCEPT"));
    b.down[Button::Back] = on(ws::joaat("INPUT_GAME_MENU_CANCEL"));
    return b;
}

int plainPadKind() {
    UINT n = 0;
    if (GetRawInputDeviceList(nullptr, &n, sizeof(RAWINPUTDEVICELIST)) != 0 || !n) return 1;
    std::vector<RAWINPUTDEVICELIST> list(n);
    n = GetRawInputDeviceList(list.data(), &n, sizeof(RAWINPUTDEVICELIST));
    if (n == UINT(-1)) return 1;
    for (UINT i = 0; i < n; i++) {
        if (list[i].dwType != RIM_TYPEHID) continue;
        RID_DEVICE_INFO info{};
        info.cbSize = sizeof info;
        UINT size = sizeof info;
        if (GetRawInputDeviceInfoW(list[i].hDevice, RIDI_DEVICEINFO, &info, &size) == UINT(-1)) continue;
        if (info.hid.dwVendorId == 0x054C && info.hid.usUsagePage == 1 && (info.hid.usUsage == 5 || info.hid.usUsage == 4)) return 2;
    }
    return 1;
}
PadWay g_padWay;
int g_plainKind = 1;
int padKind() {
    const int k = getPadKind();
    return k || g_padWay.way() != PadWay::Actions ? k : g_plainKind;
}
void logPadWay() {
    static PadWay::Way said = PadWay::None;
    if (g_padWay.way() == said) return;
    said = g_padWay.way();
    ws::log("choice box: the pad is read %s", said == PadWay::Kit ? "through UiKit" : "through the game's own menu actions (UiKit does not see it)");
}

void blockControls() {
    blockGameInput(UI_BLOCK_KEYBOARD | UI_BLOCK_PAD_NAV);
    blockGamePad(0xFFFF | UI_PAD_LT | UI_PAD_RT | UI_PAD_LS | UI_PAD_RS);

    static const uint32_t kMenu = ws::joaat("GameMenu"), kShop = ws::joaat("ShopMenu");
    vh::invoke<void>(ASK_CONTEXT, kShop, uint32_t(vh::invoke<uint64_t>(LAYER, kMenu) & 0xFFFF));
    static const uint32_t kStop[] = {ws::joaat("INPUT_MOVE_LR"), ws::joaat("INPUT_MOVE_UD"), ws::joaat("INPUT_LOOK_LR"),
                                     ws::joaat("INPUT_LOOK_UD"), ws::joaat("INPUT_ATTACK"),  ws::joaat("INPUT_AIM"),
                                     ws::joaat("INPUT_JUMP"),    ws::joaat("INPUT_SPRINT"),

                                     ws::joaat("INPUT_ENTER"),   ws::joaat("INPUT_COVER"),   ws::joaat("INPUT_RELOAD"),
                                     ws::joaat("INPUT_DUCK"),    ws::joaat("INPUT_DIVE"),    ws::joaat("INPUT_PHONE"),
                                     ws::joaat("INPUT_PICKUP"),  ws::joaat("INPUT_CONTEXT"), ws::joaat("INPUT_DETONATE"),
                                     ws::joaat("INPUT_MELEE_ATTACK"),    ws::joaat("INPUT_MELEE_GRAPPLE_ATTACK"),
                                     ws::joaat("INPUT_MELEE_BLOCK"),     ws::joaat("INPUT_OPEN_WHEEL_MENU"),
                                     ws::joaat("INPUT_TOGGLE_HOLSTER"),  ws::joaat("INPUT_SPECIAL_ABILITY"),
                                     ws::joaat("INPUT_INTERACT_LOCKON"), ws::joaat("INPUT_INTERACT_OPTION1")};
    for (const uint32_t a : kStop)
        for (const int pad : {0, 2}) vh::invoke<void>(DISABLE, pad, a, FALSE);
}

enum class State { Closed, Open, Letting };
State g_state = State::Closed;
std::vector<const Row*> g_rows;
Menu g_menu;
Presses g_presses;
World g_start;
uint64_t g_born = 0, g_lastTick = 0, g_lastInput = 0, g_closedAt = 0, g_hiddenSince = 0;
void (*g_after)() = nullptr;

int menuId() {
    static const int id = uiMenuRegister("Wardrobe Studio", 0);
    return id;
}
void close(const char* why, void (*after)()) {
    ws::log("choice box: closed (%s)%s", why, g_padWay.way() == PadWay::None ? ", no pad button came in" : "");
    uiMenuClose(menuId());
    g_state = State::Letting;
    g_closedAt = ws::now();
    g_after = after;
    after ? room::hurry() : room::rest();
}
bool overlayShown() {
    const HWND w = uiOverlayWindow();
    return w && IsWindowVisible(w);
}
const char* cantShow() {
    int w = 0, h = 0;
    getOverlaySize(&w, &h);
    if (!cfg::choiceBox) return "switched off in WardrobeStudio.ini";
    if (!uikitKeyDown()) return "UiKit.dll is older than 1.1.2";
    if (w < 320 || h < 240) return "no size of the game window";
    if (!g_start.exists || g_start.dead) return "no player";
    if (PED::IS_PED_IN_ANY_VEHICLE(ws::me(), FALSE, FALSE, FALSE)) return "in a vehicle";
    return nullptr;
}
}

bool up() { return g_state != State::Closed; }

void open() {
    if (up()) return;
    g_ped = ws::me();
    g_start = look();
    const char* no = cantShow();
    if (!no && uiMenuOpen(menuId()) == 0) no = "another menu holds the screen";
    if (no) {
        ws::log("choice box: not shown: %s", no);
        return openWardrobe();
    }
    g_rows.clear();
    for (const Row& r : kRows)
        if (r.shown()) g_rows.push_back(&r);
    g_menu = Menu{int(g_rows.size()), 0};
    g_born = g_lastTick = g_lastInput = ws::now();
    g_hiddenSince = 0;
    g_after = nullptr;
    g_presses.open(g_born);
    read();
    g_padWay.open(g_born);
    g_plainKind = plainPadKind();
    if (padKind() == 0) g_padLast = false;
    g_state = State::Open;
    ws::log("choice box: open, %d rows, UiKit sees %s", g_menu.rows, getPadKind() ? "a pad" : "no pad (the game's menu actions are read for it)");
    room::prepare();
}

void tick() {
    if (g_state == State::Closed) return;
    const uint64_t t = ws::now(), gap = t - g_lastTick;
    g_lastTick = t;

    if (g_state == State::Letting) {
        const bool held = gameInFront() && (read().any() || g_padWay.held(readActions(), t));
        if (held && t - g_closedAt < RELEASE_MAX_MS && gap < GAP_MS) return blockControls();
        g_state = State::Closed;
        if (g_after) {
            const auto run = g_after;
            g_after = nullptr;
            run();
        }
        return;
    }

    World w = look();
    w.otherMenu = uiMenuState(menuId()) != UI_MENU_ACTIVE;
    if (const char* why = giveWay(g_start, w, gap, t - g_lastInput)) return close(why, nullptr);
    g_start.health = w.health;

    const bool front = gameInFront();
    if (!front || overlayShown()) g_hiddenSince = 0;
    else if (!g_hiddenSince) g_hiddenSince = t;
    else if (t - g_hiddenSince > NOT_SHOWN_MS) return close("the overlay is not on the screen", openWardrobe);

    blockControls();
    bool pressed[kButtons] = {};
    if (!front) g_presses.disarm(), g_padWay.disarm();
    else {
        const Buttons b = read(), game = readActions();
        g_presses.step(b, t, pressed);
        bool byGame[kButtons] = {};
        g_padWay.step(g_kitPad, game, g_keys, t, byGame);
        for (int i = 0; i < kButtons; i++)
            if (byGame[i]) pressed[i] = g_padLast = true;
        if (b.any() || byGame[Up] || byGame[Down]) g_lastInput = t;
        logPadWay();
    }
    switch (g_menu.step(pressed)) {
    case Out::Choose: return close(g_rows[size_t(g_menu.sel)]->look.name, g_rows[size_t(g_menu.sel)]->run);
    case Out::Back: return close("Back", nullptr);
    case Out::Stay: break;
    }
    std::vector<ui::ChoiceRow> rows;
    for (const Row* r : g_rows) rows.push_back(r->look);
    if (!ui::choiceBox("Leonida Outfitters", rows, g_menu.sel, t - g_born, g_padLast ? padKind() : 0))
        close("the box could not be drawn", openWardrobe);
}
}
