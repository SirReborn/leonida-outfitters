// Wardrobe Studio: every worn piece can be taken off, in the wardrobe and in the store; owned outfits with a vest can be
// worn; saved outfits are kept.
// All rights reserved.

#include "takeoff.h"
#include "takeoffbare.h"
#include "underskirt.h"
#include "undieswatch.h"
#include "vestmark.h"
#include "wornwatch.h"

#include <algorithm>
#include <atomic>
#include <cstring>
#include <string>
#include <vector>

#include "third_party/minhook/include/MinHook.h"
#include "overhook.h"

#include "autoadd.h"
#include "common.h"
#include "config.h"
#include "nativeshop.h"
#include "pagecall.h"
#include "room.h"
#include "enteredwith.h"
#include "scriptcode.h"

namespace takeoff {
namespace {
constexpr uint64_t INV_ID_FROM_PED = 0x5C09919CEC2DCB5Dull;
constexpr uint64_t INV_COUNT_ITEMID = 0x0368842118780FA2ull;
constexpr uint64_t UNLOCK_VISIBLE = 0x8A50F6947A775EB4ull;
constexpr uint64_t UNLOCK_VALID = 0xA690DB2A8556E584ull;
constexpr uint64_t ITEM_INFO = 0x4023EC4D016F5443ull;
constexpr uint64_t ACTIVE_OUTFIT = 0x191BF9A5317725A0ull;
constexpr uint32_t kImageSize = 0x0B06D000u;
constexpr uint64_t kResolve = 0x526E340;
constexpr uint64_t kMetaPed = 0xFE83B0;

scriptcode::Patch g_rule{0x5E6CB0, 4, {0xB7, 0x8C, 0x68, 0x40}};
constexpr uint8_t kYes[4] = {0x1A, 0x90, 0x8D, 0xE6};

scriptcode::Patch g_armour{0x2DE7A8, 4, {0xD7, 0x32, 0x03, 0x56}};
constexpr uint8_t kNoJump[4] = {0xD7, 0x32, scriptcode::operand(1, 0), 0x56};
static_assert(scriptcode::operand(14, 0) == 0x03);

scriptcode::Patch g_refill{0x911328, 4, {0xDC, 0x32, 0xD5, 0xDC}};
constexpr uint8_t kRefillWorn[4] = {0xDC, 0x32, scriptcode::operand(8, 0), 0xDC};
static_assert(scriptcode::operand(16, 0) == 0xD5 && scriptcode::operand(8, 0) == 0xAD);

constexpr int kVestPlaces = 3;
scriptcode::Patch g_vests[kVestPlaces] = {
    {0x90F041, 23, {0x19, 0xB7, 0x3E, 0x5D, 0xAD, 0xEA, 0xD3, 0x70, 0x8C, 0xD2, 0x0D, 0x5A, 0x4B, 0x78, 0x69, 0x96, 0x87, 0xB4, 0xA5, 0xD2, 0xC3, 0xF0, 0xE1}},
    {0x84B8D0, 8, {0xDD, 0x0B, 0x1F, 0xCD, 0x55, 0x26, 0x2F, 0x99}},
    {0x84B8C8, 8, {0xAD, 0xC4, 0xF6, 0xC2, 0xB8, 0x22, 0x0D, 0xA7}}};
constexpr uint8_t kRefillTheWorn[23] = {
    0x19, 0xB7, 0xF6, 0xC2, 0x70, 0x8C, 0xD2, 0x0D, 0x3E, 0x5D, scriptcode::operand(8, 0), 0xDD, 0x0B,
    0xB1, 0xB3, 0x85, 0x06, 0xBA, 0x56, 0xC1, 0x69, 0x19, scriptcode::operand(8, 0)};
constexpr uint8_t kSameElseNext[8] = {0xE5, 0xD3, 0x20, 0xA6, scriptcode::operand(0x5D, 0), 0x69, 0x19, scriptcode::operand(6, 0)};
constexpr uint8_t kPushBought[8] = {0xAD, 0xC4, 0xB7, 0x8C, 0xDD, 0x0B, 0x92, 0x23};
const uint8_t* const kVestCode[kVestPlaces] = {kRefillTheWorn, kSameElseNext, kPushBought};
static_assert(scriptcode::operand(0x51, 0) == 0x70 && scriptcode::operand(0x38, 1) == 0x8C && scriptcode::operand(0xD1, 2) == 0xD2 && scriptcode::operand(0x9F, 3) == 0x0D);
int g_vestsTold = 0;

scriptcode::Patch g_vestOff{0x60E398, 4, {0x32, 0x03, 0x87, 0xD0}};
constexpr uint8_t kVestOff[4] = {0x32, scriptcode::operand(1, 0), 0x87, 0xD0};

scriptcode::Patch g_storeKeeps{0x911330, 22, {0x20, 0xA6, 0x61, 0x01, 0xD9, 0x03, 0x5E, 0xB1, 0xB3, 0x85, 0x49, 0xC8, 0x26, 0xC1, 0xD7, 0x32, 0xDB, 0xDD, 0x0B, 0x7B, 0xE1, 0xD5}};
constexpr uint8_t kStoreKeeps[22] = {0x20, 0xA6, 0x61, 0xDD, 0x0B, 0x7B, 0xE1, scriptcode::operand(11, 0), 0x01, 0xD9, 0x03, 0x5E,
                                     0xB1, 0xB3, 0x85, 0x49, 0xC8, 0x26, 0xC1, 0x7B, 0xE1, scriptcode::operand(16, 0)};
static_assert(scriptcode::operand(20, 0) == 0x61);

constexpr int kWearPlaces = 4;
scriptcode::Patch g_wear[kWearPlaces] = {
    {0x62BE4A, 39, {0x03, 0x8B, 0xAD, 0x68, 0x40, 0xE0, 0xD6, 0xA2, 0x52, 0xE9, 0xFA, 0x1F, 0xCD, 0x05, 0x40, 0x37, 0x22, 0xC1, 0x1A, 0x63, 0x03, 0xDB, 0x5E, 0x1F, 0xCD, 0xE5, 0x19, 0x37, 0x22, 0xC1, 0xB5, 0x4A, 0x4C, 0x45, 0x4C, 0xD5, 0x94, 0xA7, 0xB6}},
    {0x8654F7, 49, {0x03, 0x8B, 0xAD, 0x68, 0x40, 0xE0, 0xD6, 0xA2, 0x52, 0x7B, 0xE1, 0x1C, 0x1F, 0xCD, 0x05, 0x40, 0x37, 0x22, 0xC1, 0x1A, 0x63, 0x03, 0x7B, 0x5E, 0x1F, 0xCD, 0xE5, 0x19, 0x37, 0x22, 0xC1, 0xB5, 0xDC, 0x32, 0x1C, 0x45, 0x4C, 0xD5, 0x94, 0xA7, 0xB6, 0x1F, 0xCD, 0x05, 0x19, 0x37, 0x22, 0xC1, 0x1A}},
    {0x865923, 32, {0x03, 0x8B, 0xAD, 0x68, 0x40, 0xE0, 0xD6, 0xA2, 0x52, 0x7B, 0xE1, 0xB7, 0x1F, 0xCD, 0x05, 0x40, 0x37, 0x22, 0xC1, 0x1A, 0x63, 0x03, 0x12, 0x5E, 0x1F, 0xCD, 0xE5, 0x19, 0x37, 0x22, 0xC1, 0xB5}},
    {0x866108, 4, {0xB5, 0xD7, 0x32, 0x6E}}};
#define REFILL_ITEM 0xF6, 0xC2, 0x09, 0xB9, 0x98, 0x02
#define NOT_FULL 0x7A, 0x08, 0xB1, 0xB3, 0x85, 0xC5, 0x36, 0x1C, 0xC1
constexpr uint8_t kWearAction[39] = {
    0xF4, 0x10, 0xD7, 0x32, scriptcode::operand(20, 0),
    0x0D, 0xC8, REFILL_ITEM, 0xE5, 0xD3, 0xD7, 0x32, scriptcode::operand(7, 0),
    0x2C, 0x95, scriptcode::operand(0xAB, 0), scriptcode::operand(0, 1), scriptcode::operand(0, 2), scriptcode::operand(0, 3),
    NOT_FULL, 0x69, 0x19, scriptcode::operand(31, 0), 0x69, 0x19, scriptcode::operand(1, 0)};
constexpr uint8_t kRefillOfWorn[49] = {
    0xDC, 0x32, scriptcode::operand(0x24, 0), REFILL_ITEM, 0xE5, 0xD3, 0xD7, 0x32, scriptcode::operand(19, 0),
    0x56, 0x3B, 0xD0, 0x43, 0xDD, 0x0B, 0xDD, 0x0B, 0xB1, 0xB3, 0x85, 0x73, 0x25, 0x56, 0xC1,
    0x20, 0xA6, scriptcode::operand(95, 0),
    NOT_FULL, 0x69, 0x19, scriptcode::operand(25, 0), 0x69, 0x19, scriptcode::operand(1, 0), 0xDD, 0x0B};
constexpr uint8_t kWornIsWorn[32] = {
    0xDC, 0x32, scriptcode::operand(0x49, 0), REFILL_ITEM, 0xE5, 0xD3, 0x20, 0xA6, scriptcode::operand(61, 0),
    NOT_FULL, 0x69, 0x19, scriptcode::operand(43, 0), 0x69, 0x19, scriptcode::operand(1, 0), 0x69, 0x19, scriptcode::operand(1, 0)};
#undef REFILL_ITEM
#undef NOT_FULL
constexpr uint8_t kNoMark[4] = {0xB5, 0xD7, 0x32, scriptcode::operand(1, 0)};
const uint8_t* const kWearCode[kWearPlaces] = {kWearAction, kRefillOfWorn, kWornIsWorn, kNoMark};
int g_wearTold = 0;

constexpr uint8_t kNoRefill[4] = {0xDC, 0x32, scriptcode::operand(13, 0), 0xDC};
constexpr int kTilePlaces = 3;
scriptcode::Patch g_tile[kTilePlaces] = {{0x8654CC, 4, {0xB5, 0xD7, 0x32, 0x6E}}, {0x865904, 4, {0x32, 0x6E, 0xDC, 0x32}}, {0x77B634, 4, {0xD7, 0x32, 0x6E, 0xDC}}};
constexpr uint8_t kTile[kTilePlaces][4] = {{0xB5, 0xD7, 0x32, scriptcode::operand(1, 0)}, {0x32, scriptcode::operand(1, 0), 0xDC, 0x32}, {0xD7, 0x32, scriptcode::operand(1, 0), 0xDC}};
static_assert(scriptcode::operand(15, 0) == 0x6E);
int g_vestOffTold = 0, g_ourTileTold = 0;

scriptcode::Patch g_savedJump{0x76BD28, 4, {0x69, 0x19, 0xAA, 0xDD}};
scriptcode::Patch g_savedPush{0x76BD26, 2, {0x1A, 0x90}};
constexpr uint8_t kJumpIfNot[4] = {0x20, 0xA6, scriptcode::operand(10, 0), 0xDD};
constexpr uint8_t kPushArgument[2] = {0x31, 0x95};
static_assert(scriptcode::operand(3, 0) == 0xAA && scriptcode::operand(10, 0) == 0x77);
uint64_t g_savedIn = 0;
int g_savedTold = 0;

uint64_t g_base = 0;
bool g_checked = false;
bool ready() {
    if (g_checked) return g_base != 0;
    const uint64_t base = reinterpret_cast<uint64_t>(getGameBase());
    if (!base) return false;
    g_checked = true;
    auto nt = reinterpret_cast<IMAGE_NT_HEADERS64*>(base + reinterpret_cast<IMAGE_DOS_HEADER*>(base)->e_lfanew);
    if (getGameVersion() == ws::kGameBuild && nt->OptionalHeader.SizeOfImage >= kImageSize) g_base = base;
    else ws::log("take off, saved outfits: off, not game build 1.0.2.1");
    return g_base != 0;
}

scriptcode::Patch g_camera{0x792334, 4, {0x5D, 0x2A, 0x30, 0x94}};
constexpr uint8_t kKeepCamera[4] = {0x5D, 0x2A, scriptcode::operand(42, 0), 0x94};
static_assert(scriptcode::operand(17, 0) == 0x30);

scriptcode::Patch g_empty{0x605B98, 8, {0x56, 0x3B, 0x5D, 0x2A, 0xB1, 0x0F, 0x3C, 0x2D}};
constexpr uint8_t kNoPieceNotWorn[8] = {0x93, 0xBF, 0x5D, 0x2A, scriptcode::operand(17, 0), scriptcode::operand(0, 1), scriptcode::operand(0, 2), scriptcode::operand(0, 3)};
static_assert(scriptcode::operand(uint8_t(-220), 0) == 0xB1 && scriptcode::operand(0xFF, 1) == 0x0F);

constexpr uint32_t kGorehead = 0x3D1D8833u;
constexpr int kHeadPlaces = 4;
scriptcode::Patch g_heads[kHeadPlaces] = {
    {0x1E1878, 4, {0x1D, 0x94, 0xA7, 0xB6}}, {0x1E1850, 4, {0x73, 0x4D, 0x60, 0x6E}},
    {0x1E1854, 4, {0x39, 0x5D, 0x7B, 0x94}}, {0x1E18C8, 4, {0x69, 0x19, 0xBB, 0x19}}};
constexpr uint8_t kHeads[kHeadPlaces][4] = {
    {scriptcode::operand(4, 0), scriptcode::operand(0, 1), scriptcode::operand(0, 2), scriptcode::operand(0, 3)},
    {scriptcode::operand(uint8_t(kGorehead & 0xFF), 0), scriptcode::operand(uint8_t(kGorehead >> 8 & 0xFF), 1),
     scriptcode::operand(uint8_t(kGorehead >> 16 & 0xFF), 2), scriptcode::operand(uint8_t(kGorehead >> 24 & 0xFF), 3)},
    {0x51, 0x3B, scriptcode::operand(178, 0), scriptcode::operand(0, 1)},
    {0x69, 0x19, scriptcode::operand(uint8_t(-126), 0), 0x19}};
static_assert(scriptcode::operand(184, 0) == 0x1D && scriptcode::operand(0xBE, 0) == 0x73 && scriptcode::operand(0xF8, 3) == 0x6E &&
              scriptcode::operand(38, 0) == 0x7B && scriptcode::operand(102, 0) == 0xBB);
int g_headsTold = 0;

scriptcode::Patch g_helmet{0x2D0D85, 1, {0x51}, {}, false, scriptcode::kGamemodes};
constexpr scriptcode::Patch kHelmetBefore{0x2D0D83, 2, {0xF6, 0xC2}, {}, false, scriptcode::kGamemodes};
constexpr scriptcode::Patch kHelmetAfter{0x2D0D86, 3, {0x8E, 0x1C, 0x03}, {}, false, scriptcode::kGamemodes};
constexpr uint8_t kNoCategory[1] = {scriptcode::operand(0x45, 0)};
static_assert(scriptcode::operand(0x44, 0) == 0x51 && scriptcode::operand(0x12, 1) == 0x8E && scriptcode::operand(0x9F, 2) == 0x1C &&
              scriptcode::operand(0x11, 3) == 0x03 && kNoCategory[0] == 0xBC);

constexpr uint32_t kBagStraps = 0x36F78B53u, kGunStraps = 0xE6D5B700u;
constexpr int kTagPlaces = 2;
scriptcode::Patch g_bags[kTagPlaces] = {{0x76DFBF, 6, {0xF6, 0xC2, 0x0B, 0xE9, 0xEA, 0x81}}, {0x76DFDB, 6, {0xF6, 0xC2, 0xF6, 0xB4, 0xE4, 0x9A}}};
#define WS_PUSH(tag) {0xF6, 0xC2, scriptcode::operand(uint8_t((tag) & 0xFF), 0), scriptcode::operand(uint8_t((tag) >> 8 & 0xFF), 1), \
                      scriptcode::operand(uint8_t((tag) >> 16 & 0xFF), 2), scriptcode::operand(uint8_t((tag) >> 24 & 0xFF), 3)}
constexpr uint8_t kBags[kTagPlaces][6] = {WS_PUSH(kBagStraps), WS_PUSH(kGunStraps)};
#undef WS_PUSH
static_assert(scriptcode::operand(0x76, 0) == 0x0B && scriptcode::operand(0x39, 1) == 0xE9 && scriptcode::operand(0xC9, 2) == 0xEA &&
              scriptcode::operand(0x6B, 3) == 0x81);
int g_bagsTold = 0;

struct Rule {
    scriptcode::Patch& code;
    const uint8_t* ours;
    const char* name;
    int told = 0;
};
Rule g_takeOffRule{g_rule, kYes, "take off: any worn piece"};
Rule g_armourRule{g_armour, kNoJump, "owned outfits with a vest: can be worn"};
Rule g_refillRule{g_refill, kRefillWorn, "store: an owned vest that is not worn can be put on"};
Rule g_cameraRule{g_camera, kKeepCamera, "wardrobe camera: a list without a setting keeps the last one"};
Rule g_emptyRule{g_empty, kNoPieceNotWorn, "an outfit with no pieces: can be put on"};

bool keepRule(Rule& r) {
    const uint64_t program = scriptcode::shared();
    if (!program) {
        static const uint64_t since = ws::now();
        if (!r.told && ws::now() - since > 15000) {
            ws::log("%s: NOT on yet, the wardrobe script is not found", r.name);
            r.told = 3;
        }
        return false;
    }
    if (r.code.on && !scriptcode::isGame(program, r.code)) return true;
    const bool ok = scriptcode::put(program, r.code, r.ours);
    if (r.told != (ok ? 1 : 2)) ws::log("%s: %s", r.name, ok ? "on" : "NOT on, the script is not as expected");
    r.told = ok ? 1 : 2;
    return true;
}

void keepHelmets() {
    static int told = 0;
    const uint64_t program = scriptcode::gamemodes();
    if (!program) return;
    scriptcode::Patch in = g_helmet;
    memcpy(in.game, kNoCategory, sizeof kNoCategory);
    if (g_helmet.on && scriptcode::isGame(program, in)) return;
    const bool ok = scriptcode::isGame(program, kHelmetBefore) && scriptcode::isGame(program, kHelmetAfter) && scriptcode::put(program, g_helmet, kNoCategory);
    if (told != (ok ? 1 : 2)) ws::log("helmets: %s", ok ? "stay on indoors: on" : "NOT on, the script is not as expected: left alone");
    told = ok ? 1 : 2;
}

bool headsBack(uint64_t program) {
    for (int i = kHeadPlaces - 1; i >= 0; i--)
        if (!scriptcode::restoreOurs(program, g_heads[i])) return false;
    return true;
}

void keepHeads() {
    const uint64_t program = scriptcode::shared();
    if (!program) return;
    int game = 0, ours = 0;
    for (const auto& p : g_heads) {
        if (scriptcode::isGame(program, p)) game++;
        else if (p.on) ours++;
    }
    if (ours == kHeadPlaces) return;
    bool ok = game == kHeadPlaces || (ours && headsBack(program));
    for (int i = 0; ok && i < kHeadPlaces; i++) ok = scriptcode::put(program, g_heads[i], kHeads[i]);
    if (!ok) headsBack(program);
    if (g_headsTold != (ok ? 1 : 2)) ws::log("mannequin heads: %s", ok ? "can be worn: on" : "NOT on, the script is not as expected");
    g_headsTold = ok ? 1 : 2;
}

bool savedBack() {
    const bool push = scriptcode::restoreOurs(g_savedIn, g_savedPush);
    return scriptcode::restoreOurs(g_savedIn, g_savedJump) && push;
}

void keepSaved() {
    static const uint64_t since = ws::now();
    static uint64_t next = 0;
    if (ws::now() >= next) {
        next = ws::now() + (g_savedIn ? 1000 : 0);
        if (const uint64_t program = nativeshop::programOf(scriptcode::kShared)) g_savedIn = program;
    }
    if (!g_savedIn) {
        if (!g_savedTold && ws::now() - since > 15000) {
            ws::log("saved outfits: NOT kept yet, the wardrobe script is not found");
            g_savedTold = 3;
        }
        return;
    }
    const bool jump = scriptcode::isGame(g_savedIn, g_savedJump), push = scriptcode::isGame(g_savedIn, g_savedPush);
    if (g_savedJump.on && g_savedPush.on && !jump && !push) return;
    if (g_savedTold == 2 && !(jump && push)) return;
    const bool ok = jump && push && scriptcode::put(g_savedIn, g_savedJump, kJumpIfNot) && scriptcode::put(g_savedIn, g_savedPush, kPushArgument);
    if (!ok && (g_savedJump.on || g_savedPush.on)) savedBack();
    if (g_savedTold != (ok ? 1 : 2))
        ws::log("saved outfits: %s", ok ? "kept: on" : "NOT kept, the script is not as expected: the game can empty them");
    g_savedTold = ok ? 1 : 2;
}

bool bagsBack(uint64_t program) {
    bool all = true;
    for (auto& p : g_bags) all = scriptcode::restoreOurs(program, p) && all;
    return all;
}

void keepBags() {
    const uint64_t program = scriptcode::shared();
    if (!program) return;
    int game = 0, ours = 0;
    for (const auto& p : g_bags) {
        if (scriptcode::isGame(program, p)) game++;
        else if (p.on) ours++;
    }
    if (ours == kTagPlaces) return;
    bool ok = game + ours == kTagPlaces;
    for (int i = 0; ok && i < kTagPlaces; i++) ok = scriptcode::put(program, g_bags[i], kBags[i]);
    if (!ok) bagsBack(program);
    if (g_bagsTold != (ok ? 1 : 2)) ws::log("bags: %s", ok ? "shown on the wardrobe page: on" : "NOT shown on the wardrobe page, the script is not as expected: left alone");
    g_bagsTold = ok ? 1 : 2;
}

bool isOurs(uint64_t program, const scriptcode::Patch& p) {
    if (!p.on) return false;
    scriptcode::Patch in = p;
    memcpy(in.game, p.ours, p.size);
    return scriptcode::isGame(program, in);
}

bool vestsBack(uint64_t program) {
    for (int i = kVestPlaces - 1; i >= 0; i--)
        if (!scriptcode::restoreOurs(program, g_vests[i])) return false;
    return true;
}

void keepVests() {
    const uint64_t program = scriptcode::shared();
    if (!program) return;
    const bool wearable = isOurs(program, g_armour) && isOurs(program, g_refill);
    int game = 0, ours = 0;
    for (const auto& p : g_vests) {
        if (scriptcode::isGame(program, p)) game++;
        else if (isOurs(program, p)) ours++;
    }
    if (wearable && ours == kVestPlaces) return;
    bool ok = wearable && game + ours == kVestPlaces && (!ours || vestsBack(program));
    for (int i = 0; ok && i < kVestPlaces; i++) ok = scriptcode::put(program, g_vests[i], kVestCode[i]);
    if (!ok)
        for (const auto& p : g_vests)
            if (p.on) { vestsBack(program); break; }
    const int now = ok ? 1 : wearable ? 2 : 4;
    if (g_vestsTold != now)
        ws::log("bought vests stay owned: %s", ok ? "on" : wearable ? "NOT on, the script is not as expected" : "NOT on, an owned vest could not be put on again");
    g_vestsTold = now;
}

bool wearBack(uint64_t program) {
    bool all = true;
    for (auto& p : g_wear) if (p.on) all = scriptcode::restoreOurs(program, p) && all;
    return all;
}

void keepWear() {
    const uint64_t program = scriptcode::shared();
    if (!program) return;
    const bool wearable = isOurs(program, g_armour) && isOurs(program, g_refill);
    bool ok = wearable;
    for (const auto& p : g_wear) ok = ok && (isOurs(program, p) || scriptcode::isGame(program, p));
    for (int i = 0; ok && i < kWearPlaces; i++)
        if (!isOurs(program, g_wear[i])) ok = scriptcode::put(program, g_wear[i], kWearCode[i]);
    if (!ok) wearBack(program);
    const int now = ok ? 1 : wearable ? 2 : 4;
    if (g_wearTold != now)
        ws::log("an owned vest can be chosen whatever the armour: %s", ok ? "on" : wearable ? "NOT on, the script is not as expected" : "NOT on, a rule it needs is not in");
    g_wearTold = now;
}

bool storeRules(uint64_t program) {
    bool all = !isOurs(program, g_refill) || memcmp(g_refill.ours, kRefillWorn, 4) == 0 || scriptcode::put(program, g_refill, kRefillWorn);
    for (auto& p : g_tile) if (p.on) all = scriptcode::restoreOurs(program, p) && all;
    return all;
}

bool vestOffBack(uint64_t program) {
    return scriptcode::restoreOurs(program, g_vestOff) && scriptcode::restoreOurs(program, g_storeKeeps);
}

void keepVestOff(bool ourPage) {
    const uint64_t program = scriptcode::shared();
    if (!program) return;
    const bool possible = cfg::takeOffAny && isOurs(program, g_rule) && isOurs(program, g_armour) && isOurs(program, g_refill);
    const auto fits = [&](const scriptcode::Patch& p) { return isOurs(program, p) || scriptcode::isGame(program, p); };
    bool ok = possible && fits(g_storeKeeps) && fits(g_vestOff);
    if (ok && !isOurs(program, g_storeKeeps)) ok = scriptcode::put(program, g_storeKeeps, kStoreKeeps);
    if (ok && !isOurs(program, g_vestOff)) ok = scriptcode::put(program, g_vestOff, kVestOff);
    if (!ok && (g_vestOff.on || g_storeKeeps.on)) vestOffBack(program);
    if (g_vestOffTold != (ok ? 1 : 2) && (ok || cfg::takeOffAny))
        ws::log("a worn vest can be taken off (our page, at home): %s", ok ? "on" : possible ? "NOT on, the script is not as expected" : "NOT on, a rule it needs is not in");
    g_vestOffTold = ok ? 1 : 2;

    bool ours = ok && ourPage && isOurs(program, g_wear[3]);
    for (const auto& p : g_tile) ours = ours && fits(p);
    if (ok && ourPage && g_ourTileTold != (ours ? 1 : 2)) {
        if (!ours) ws::log("our page: a worn vest: the tile is not as expected, it sells the refill as the store does");
        g_ourTileTold = ours ? 1 : 2;
    }
    if (!ours) { storeRules(program); return; }
    for (int i = 0; ours && i < kTilePlaces; i++)
        if (!isOurs(program, g_tile[i])) ours = scriptcode::put(program, g_tile[i], kTile[i]);
    if (ours && memcmp(g_refill.ours, kNoRefill, 4) != 0) ours = scriptcode::put(program, g_refill, kNoRefill);
    if (!ours) storeRules(program);
}

struct Worn { uint32_t item, category; };
int readWorn(const Ped& p, Worn* out, int most) {
    alignas(16) uint64_t handle[2];
    static_assert(sizeof(Ped) == 16);
    memcpy(handle, &p, sizeof handle);
    int n = 0;
    __try {
        const uint64_t ped = reinterpret_cast<uint64_t (*)(const void*)>(g_base + kResolve)(handle);
        if (!ped) return 0;
        const uint32_t ecs = *reinterpret_cast<const uint32_t*>(ped + 0x9C);
        const uint64_t meta = ecs ? reinterpret_cast<uint64_t (*)(uint32_t)>(g_base + kMetaPed)(ecs) : 0;
        if (!meta) return 0;
        const uint32_t count = *reinterpret_cast<const uint32_t*>(meta + 0x160);
        if (count > 512) return 0;
        for (uint32_t i = 0; i < count && n < most; i++) {
            const uint64_t block = *reinterpret_cast<const uint64_t*>(meta + 0x168 + uint64_t(i / 3) * 8);
            const uint64_t kit = *reinterpret_cast<const uint64_t*>(block + uint64_t(i % 3) * 0x28);
            out[n++] = {*reinterpret_cast<const uint32_t*>(kit + 0x50), *reinterpret_cast<const uint32_t*>(kit + 0x54)};
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) {}
    return n;
}

}
unsigned wornStyle(const Ped& p, unsigned item) {
    alignas(16) uint64_t handle[2];
    memcpy(handle, &p, sizeof handle);
    __try {
        const uint64_t ped = reinterpret_cast<uint64_t (*)(const void*)>(g_base + kResolve)(handle);
        const uint32_t ecs = ped ? *reinterpret_cast<const uint32_t*>(ped + 0x9C) : 0;
        const uint64_t meta = ecs ? reinterpret_cast<uint64_t (*)(uint32_t)>(g_base + kMetaPed)(ecs) : 0;
        if (!meta) return 0;
        const uint32_t count = *reinterpret_cast<const uint32_t*>(meta + 0x160);
        if (count > 512) return 0;
        for (uint32_t i = 0; i < count; i++) {
            const uint64_t block = *reinterpret_cast<const uint64_t*>(meta + 0x168 + uint64_t(i / 3) * 8);
            const uint64_t record = *reinterpret_cast<const uint64_t*>(block + uint64_t(i % 3) * 0x28 + 8);
            if (record && *reinterpret_cast<const uint32_t*>(record) == item) return *reinterpret_cast<const uint32_t*>(record + 4);
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) {}
    return 0;
}
int wornPieces(const Ped& p, WornPiece* out, int most) {
    if (!ready()) return 0;
    alignas(16) uint64_t handle[2];
    memcpy(handle, &p, sizeof handle);
    int n = 0;
    __try {
        const uint64_t ped = reinterpret_cast<uint64_t (*)(const void*)>(g_base + kResolve)(handle);
        const uint32_t ecs = ped ? *reinterpret_cast<const uint32_t*>(ped + 0x9C) : 0;
        const uint64_t meta = ecs ? reinterpret_cast<uint64_t (*)(uint32_t)>(g_base + kMetaPed)(ecs) : 0;
        if (!meta) return 0;
        const uint32_t count = *reinterpret_cast<const uint32_t*>(meta + 0x160);
        if (count > 512) return 0;
        for (uint32_t i = 0; i < count && n < most; i++) {
            const uint64_t at = *reinterpret_cast<const uint64_t*>(meta + 0x168 + uint64_t(i / 3) * 8) + uint64_t(i % 3) * 0x28;
            const uint64_t kit = *reinterpret_cast<const uint64_t*>(at), record = *reinterpret_cast<const uint64_t*>(at + 8);
            const uint32_t item = *reinterpret_cast<const uint32_t*>(kit + 0x50);
            out[n++] = {item, record && *reinterpret_cast<const uint32_t*>(record) == item ? *reinterpret_cast<const uint32_t*>(record + 4) : 0, *reinterpret_cast<const uint32_t*>(kit + 0x54),
                        record && *reinterpret_cast<const uint32_t*>(record) == item ? *reinterpret_cast<const uint32_t*>(record + 8) : 0};
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) { return 0; }
    return n;
}
unsigned long long wornSum(const Ped& p) {
    alignas(16) uint64_t handle[2];
    memcpy(handle, &p, sizeof handle);
    uint64_t sum = 0;
    __try {
        const uint64_t ped = reinterpret_cast<uint64_t (*)(const void*)>(g_base + kResolve)(handle);
        const uint32_t ecs = ped ? *reinterpret_cast<const uint32_t*>(ped + 0x9C) : 0;
        const uint64_t meta = ecs ? reinterpret_cast<uint64_t (*)(uint32_t)>(g_base + kMetaPed)(ecs) : 0;
        if (!meta) return 0;
        const uint32_t count = *reinterpret_cast<const uint32_t*>(meta + 0x160);
        if (count > 512) return 0;
        for (uint32_t i = 0; i < count; i++) {
            const uint64_t block = *reinterpret_cast<const uint64_t*>(meta + 0x168 + uint64_t(i / 3) * 8);
            const uint64_t record = *reinterpret_cast<const uint64_t*>(block + uint64_t(i % 3) * 0x28 + 8);
            if (record) sum = wornwatch::mix(sum, *reinterpret_cast<const uint32_t*>(record), *reinterpret_cast<const uint32_t*>(record + 4));
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) { return 0; }
    return sum;
}
namespace {

constexpr uint64_t kGetItem = 0x3E8A4B0;
constexpr uint8_t kGetItemGame[] = {0x56, 0x57, 0x48, 0x83, 0xEC, 0x28, 0x83, 0x79, 0x10, 0x00};
constexpr uint32_t kTattoos = 0x81DA4472, kVests = 0x1D2C5001, kVestSlot = 0x9FD13851;
constexpr int kMostUnmarked = 64;
using GetItem = void (*)(void*);
GetItem g_getItem = nullptr;
std::atomic<VestRecord> g_vestRecord{nullptr};
std::atomic<ItemRecord> g_itemRecord{nullptr};
std::atomic<uint32_t> g_unmarked[kMostUnmarked];
std::atomic<int32_t> g_unmarkedInv{0};
Ped g_unmarkedPed{};
thread_local bool t_trueMark = false;

constexpr uint64_t INV_FIND_GUID_AT_SLOT = 0x1CBF7518D855D957ull;
constexpr uint64_t INV_CHILDREN_IN_SLOT = 0x60C53ABAFCC11B47ull;
constexpr uint64_t INV_CHILD = 0x4DA0A53541FEDA8Eull;
constexpr uint64_t ITEM_HAS_TAG = 0xA52A97A900A04A9Full;
constexpr uint32_t kArmourTag = 0x3D627EF9, kVestCategory = 0xF8BB65BE;
vestmark::Marks g_marks;
std::atomic<uint32_t> g_markItem[vestmark::kMost], g_markLevel[vestmark::kMost];
std::atomic<int32_t> g_markInv{0};
std::atomic<uint32_t> g_markPressed{0};
std::atomic<uint64_t> g_markPressedAt{0};
Ped g_markPed{};

vestmark::Body bodyOf(const Worn* worn, int n, uint32_t item) {
    vestmark::Body is = n > 0 ? vestmark::kBare : vestmark::kOther;
    for (int i = 0; i < n; i++) {
        if (worn[i].item == item) return vestmark::kOnIt;
        if (worn[i].category == kVestCategory) is = vestmark::kOther;
    }
    return is;
}
bool markedButOff(uint32_t item) {
    vestmark::Level level = vestmark::kNone;
    for (int i = 0; i < vestmark::kMost; i++)
        if (g_markItem[i].load(std::memory_order_acquire) == item) level = vestmark::Level(g_markLevel[i].load(std::memory_order_relaxed));
    if (!item || level == vestmark::kNone) return false;
    const bool pressed = g_markPressed.load() == item && ws::now() - g_markPressedAt.load() < vestmark::kPress;
    if (level == vestmark::kIfPressed && !pressed) return false;
    Worn worn[512];
    return vestmark::notWorn(level, bodyOf(worn, readWorn(g_markPed, worn, 512), item), pressed);
}

bool tellNotWorn(uint32_t item, bool off) {
    static thread_local pagecall::Frame f[96];
    const uint64_t thread = nativeshop::scriptThread();
    const int n = thread ? pagecall::frames(thread, f, 96) : 0;
    bool asks = false, press = false;
    for (int i = 0; i < n; i++) {
        const uint32_t at = f[i].offset;
        const bool a = at >= vestmark::kAsks && at < vestmark::kAsksEnd;
        const bool b = (at >= vestmark::kStore && at < vestmark::kStoreEnd) || (at >= vestmark::kHome && at < vestmark::kHomeEnd);
        if ((a || b) && pagecall::f32(f[i].program + 0x10) == scriptcode::kShared) asks |= a, press |= b;
    }
    if (asks && press) {
        g_markPressedAt = ws::now();
        g_markPressed = off ? 0 : item;
    }
    return asks && off;
}

void onGetItem(void* call) {
    perf::game(perf::kHookGetItem, g_getItem, call);
    if (t_trueMark) return;
    const VestRecord to = g_vestRecord.load(std::memory_order_acquire);
    const int32_t markInv = g_markInv.load(std::memory_order_acquire);
    if (to || markInv) {
        uint32_t vest = 0;
        bool worn = false, here = false;
        __try {
            auto** c = static_cast<uint64_t**>(call);
            const auto* out = reinterpret_cast<const uint8_t*>(c[0][2]);
            if ((*c[1] & 0xFF) && out && *reinterpret_cast<const uint32_t*>(out + 0x24) == kVestSlot) vest = *reinterpret_cast<const uint32_t*>(out + 0x10), worn = out[0x28] != 0;
            here = markInv && static_cast<int32_t>(c[0][0]) == markInv;
        } __except (EXCEPTION_EXECUTE_HANDLER) { vest = 0; }
        if (vest && worn && here) {
            const bool off = markedButOff(vest);
            if (tellNotWorn(vest, off)) {
                __try { reinterpret_cast<uint8_t*>(static_cast<uint64_t**>(call)[0][2])[0x28] = 0; } __except (EXCEPTION_EXECUTE_HANDLER) {}
            }
            worn = !off;
        }
        if (vest && to) to(vest, worn);
    }
    if (const ItemRecord tell = g_itemRecord.load(std::memory_order_acquire)) {
        uint32_t item = 0;
        __try {
            auto** c = static_cast<uint64_t**>(call);
            const auto* out = reinterpret_cast<const uint8_t*>(c[0][2]);
            if ((*c[1] & 0xFF) && out) item = *reinterpret_cast<const uint32_t*>(out + 0x10);
        } __except (EXCEPTION_EXECUTE_HANDLER) { item = 0; }
        if (item) tell(item);
    }
    __try {
        auto** c = static_cast<uint64_t**>(call);
        auto* out = reinterpret_cast<uint8_t*>(c[0][2]);
        if ((*c[1] & 0xFF) && out && out[0x28] && nativeshop::readsUnworn(*reinterpret_cast<const uint32_t*>(out + 0x10))) { out[0x28] = 0; return; }
    } __except (EXCEPTION_EXECUTE_HANDLER) {}
    const int32_t inv = g_unmarkedInv.load(std::memory_order_acquire);
    if (!inv) return;
    __try {
        auto** c = static_cast<uint64_t**>(call);
        if (!(*c[1] & 0xFF) || static_cast<int32_t>(c[0][0]) != inv) return;
        auto* out = reinterpret_cast<uint8_t*>(c[0][2]);
        if (!out || out[0x28]) return;
        const uint32_t item = *reinterpret_cast<const uint32_t*>(out + 0x10);
        bool ours = false;
        for (auto& u : g_unmarked) if (item && u.load(std::memory_order_relaxed) == item) { ours = true; break; }
        if (!ours) return;
        Worn worn[512];
        const int n = readWorn(g_unmarkedPed, worn, 512);
        for (int i = 0; i < n; i++) if (worn[i].item == item) { out[0x28] = 1; return; }
    } __except (EXCEPTION_EXECUTE_HANDLER) {}
}

bool g_getItemOn = false;
void hookGetItem() {
    auto* fn = reinterpret_cast<uint8_t*>(g_base + kGetItem);

    const bool hooked = fn[0] == 0xE9 || (fn[0] == 0xFF && fn[1] == 0x25);
    const char* why = !hooked && memcmp(fn, kGetItemGame, sizeof kGetItemGame) != 0 ? "its code is not as expected" : nullptr;
    if (!why) {
        MH_STATUS st = MH_Initialize();
        if (st == MH_OK || st == MH_ERROR_ALREADY_INITIALIZED) st = MH_CreateHook(fn, reinterpret_cast<void*>(perf::hooked<perf::kHookGetItem, &onGetItem>), reinterpret_cast<void**>(&g_getItem));
        if (st == MH_OK) st = MH_EnableHook(fn);
        if (st != MH_OK) why = MH_StatusToString(st);
    }
    g_getItemOn = !why;
    ws::log("take off: several pieces in one slot: %s%s", why ? "NOT on: " : "on", why ? why : hooked ? " (after another mod's hook)" : "");
}

void findUnmarked(const Ped& p, const std::vector<uint32_t>& items) {
    if (!takeoff::hookMarks()) return;
    static std::vector<uint32_t> before, told;
    std::vector<uint32_t> now;
    const int32_t inv = vh::invoke<int32_t>(INV_ID_FROM_PED, p);
    t_trueMark = true;
    for (uint32_t item : items) {
        alignas(16) uint8_t info[0x40] = {};
        if (!vh::invoke<bool>(ITEM_INFO, (uint64_t)item, reinterpret_cast<uint64_t>(info), (uint64_t)0)) continue;
        uint32_t cls; memcpy(&cls, info + 4, 4);
        unsigned slot = 0;
        if (cls != kTattoos && cls != kVests && autoadd::markedWorn(inv, item, &slot) == 0) now.push_back(item);
    }
    t_trueMark = false;
    std::vector<uint32_t> both;
    for (uint32_t item : now)
        if (std::find(before.begin(), before.end(), item) != before.end() && both.size() < kMostUnmarked) both.push_back(item);
    before = now;
    if (memcmp(&g_unmarkedPed, &p, sizeof p) != 0) {
        g_unmarkedInv.store(0, std::memory_order_release);
        g_unmarkedPed = p;
    }
    for (size_t i = 0; i < kMostUnmarked; i++) g_unmarked[i].store(i < both.size() ? both[i] : 0, std::memory_order_relaxed);
    g_unmarkedInv.store(both.empty() || inv == -1 ? 0 : inv, std::memory_order_release);
    if (both != told) {
        told = both;
        std::string list;
        char one[12];
        for (uint32_t item : both) { snprintf(one, sizeof one, " %08X", item); list += one; }
        ws::log("take off: on the body without the game's mark:%s", both.empty() ? " none" : list.c_str());
    }
}

void keepVestMarks() {
    static uint64_t next = 0;
    const uint64_t now = ws::now();
    if (now < next) return;
    next = now + 100;
    const Ped p = ws::me();
    if (!ws::exists(p) || !takeoff::hookMarks()) { g_markInv = 0; return; }
    if (memcmp(&g_markPed, &p, sizeof p) != 0) {
        g_markInv = 0;
        g_markPressed = 0;
        g_marks.begin();
        g_markPed = p;
    }
    static Worn worn[512];
    const int bodyCount = readWorn(p, worn, 512);
    if (bodyCount <= 0) return;
    const int32_t id = vh::invoke<int32_t>(INV_ID_FROM_PED, p);
    const uint64_t inv = uint64_t(int64_t(id));
    alignas(16) uint64_t wardrobe[2] = {};
    uint32_t marked[vestmark::kMost];
    vestmark::Body body[vestmark::kMost];
    int n = 0;
    if (id != -1 && vh::invoke<bool>(INV_FIND_GUID_AT_SLOT, inv, uint64_t(4), reinterpret_cast<uint64_t>(wardrobe))) {
        const int owned = vh::invoke<int32_t>(INV_CHILDREN_IN_SLOT, inv, reinterpret_cast<uint64_t>(wardrobe), uint64_t(kVestSlot));
        for (int i = 0; i < owned && n < vestmark::kMost; i++) {
            alignas(16) uint8_t out[0x80] = {};
            if (!vh::invoke<bool>(INV_CHILD, inv, reinterpret_cast<uint64_t>(wardrobe), uint64_t(kVestSlot), uint64_t(i), reinterpret_cast<uint64_t>(out)) || !out[0x28]) continue;
            uint32_t item; memcpy(&item, out + 0x10, 4);
            if (!item || !vh::invoke<bool>(ITEM_HAS_TAG, uint64_t(item), uint64_t(kArmourTag), uint64_t(0))) continue;
            marked[n] = item;
            body[n++] = bodyOf(worn, bodyCount, item);
        }
    }
    g_marks.step(now, marked, body, n);
    static uint32_t told = 0;
    uint32_t off = 0;
    for (int i = 0; i < vestmark::kMost; i++) {
        const auto level = g_marks.level(i, now);
        g_markItem[i].store(0, std::memory_order_release);
        g_markLevel[i].store(level, std::memory_order_release);
        g_markItem[i].store(g_marks.v[i].item, std::memory_order_release);
        if (level == vestmark::kOff) off = g_marks.v[i].item;
    }
    g_markInv.store(n ? id : 0, std::memory_order_release);
    if (off && off != told) ws::log("vest: %08X is off, the game left its mark: the pages show it as not worn", off);
    told = off;
}

std::vector<uint32_t> g_pageWorn, g_fresh;
bool g_pageOn = false;

void chosen(const std::vector<uint32_t>& items) {
    std::vector<uint32_t> still;
    for (uint32_t item : g_fresh) if (std::find(items.begin(), items.end(), item) != items.end()) still.push_back(item);
    if (!still.empty()) autoadd::wearing(still.data(), int(still.size()), "came with a choice on the page");
    g_fresh.clear();
    for (uint32_t item : items)
        if (std::find(g_pageWorn.begin(), g_pageWorn.end(), item) == g_pageWorn.end()) g_pageWorn.push_back(item), g_fresh.push_back(item);
}

enteredwith::Entry g_entry;
bool cameIn(unsigned item) { return g_entry.had(item); }

void logWorn() {
    static uint64_t next = 0;
    static std::vector<uint32_t> was;
    if (ws::now() < next) return;
    next = ws::now() + 1000;
    const Ped p = ws::me();
    if (!ws::exists(p) || ENTITY::IS_ENTITY_DEAD(p)) return;
    const std::string name = ws::who(p);
    if (name == "Other") return;
    static Worn worn[512];
    const int n = readWorn(p, worn, 512);
    std::vector<uint32_t> items;
    for (int i = 0; i < n; i++) items.push_back(worn[i].item);
    static undieswatch::Watch under;
    static std::string whose;
    if (name != whose || items.empty()) under.reset(), whose = name;
    else if (undieswatch::Look before, now = undieswatch::lookOf(worn, n); under.step(now, before))
        ws::log("underwear: %08X -> %08X, skirt or dress %08X -> %08X%s", before.undies, now.undies, before.over, now.over,
                undieswatch::swapped(before, now) ? "  <- the game's black one came with it" : "");
    if (cfg::takeOffAny) findUnmarked(p, items);

    const bool busy = nativeshop::busy();
    if (g_pageOn && !items.empty()) {
        chosen(items);
        if (!busy && g_fresh.empty()) g_pageOn = false;
    }
    static Ped before{};
    const bool indoors = INTERIOR::GET_INTERIOR_FROM_ENTITY(p) != 0;
    if (!items.empty()) {
        g_entry.look(items, indoors, memcmp(&p, &before, sizeof p) != 0, ws::now());
        before = p;
    }
    if (cfg::ownWorn && !busy && !room::inside() && indoors) autoadd::wearing(items.data(), n, "indoors", &cameIn);
    if (!cfg::details || items.empty() || items == was) return;
    was = items;
    const uint64_t inv = (uint64_t)(int64_t)vh::invoke<int32_t>(INV_ID_FROM_PED, p);
    const uint32_t outfit = (uint32_t)vh::invoke<int32_t>(ACTIVE_OUTFIT, (uint64_t)(name == "Lucia" ? ws::kLucia : ws::kJason), (uint64_t)0);
    ws::detail("worn: %s, %d pieces, stored outfit %08X", name.c_str(), n, outfit);
    for (int i = 0; i < n; i++) {
        const uint64_t item = worn[i].item;
        alignas(16) uint8_t info[0x40] = {};
        uint32_t cls = 0;
        const bool known = vh::invoke<bool>(ITEM_INFO, item, reinterpret_cast<uint64_t>(info), (uint64_t)0);
        if (known) memcpy(&cls, info + 4, 4);
        const int32_t a = vh::invoke<int32_t>(INV_COUNT_ITEMID, inv, item, (uint64_t)0), b = vh::invoke<int32_t>(INV_COUNT_ITEMID, inv, item, (uint64_t)1);
        const bool entry = vh::invoke<bool>(UNLOCK_VALID, item, (uint64_t)0), visible = vh::invoke<bool>(UNLOCK_VISIBLE, item, (uint64_t)0);
        const bool owned = a > 0 || b > 0;
        unsigned slot = 0;
        t_trueMark = true;
        const int marked = known && owned ? autoadd::markedWorn((int)(int32_t)inv, worn[i].item, &slot) : -1;
        t_trueMark = false;
        ws::detail("worn:   %08X category %08X class %08X slot %08X marked worn %s | item record %s, unlock entry %s, visible %s, owned %s (%d / %d)%s",
                worn[i].item, worn[i].category, cls, slot, marked < 0 ? "?" : marked ? "yes" : "NO", known ? "yes" : "NO", entry ? "yes" : "NO", visible ? "yes" : "NO", owned ? "yes" : "NO", a, b,
                known && (!visible || !owned) ? "  <- blocks saving, unless a hat or glasses" : "");
    }
}
}

void tick() {
    if (!ready()) return;
    if (cfg::keepSaved) keepSaved();
    static uint64_t next = 0;
    if (ws::now() >= next) {
        const bool found = keepRule(g_armourRule);
        if (g_armourRule.told == 1) keepRule(g_refillRule);
        keepVests();
        keepWear();
        keepRule(g_cameraRule);
        keepRule(g_emptyRule);
        underskirt::keep();
        keepBags();
        if (cfg::takeOffAny) keepRule(g_takeOffRule), takeoffbare::keep();
        if (cfg::mannequinHeads) keepHeads();
        if (cfg::helmetsStay) keepHelmets();
        if (found) next = ws::now() + 1000;
    }
    keepVestOff(nativeshop::busy());
    if (cfg::takeOffAny) keepVestMarks();
    logWorn();
}

int wornKits(const Ped& p, unsigned* out, int most) {
    if (!ready()) return 0;
    static Worn worn[512];
    const int n = readWorn(p, worn, std::min(most, 512));
    for (int i = 0; i < n; i++) out[i] = worn[i].item;
    return n;
}

void onVestRecord(VestRecord to) { g_vestRecord.store(to, std::memory_order_release); }

void onItemRecord(ItemRecord to) { g_itemRecord.store(to, std::memory_order_release); }

void trueMarks(bool on) { t_trueMark = on; }

bool vestOff(unsigned vest) { return markedButOff(vest); }

bool hookMarks() {
    static std::atomic<bool> tried{false};
    if (!tried.exchange(true)) hookGetItem();
    return g_getItemOn;
}

void pageOpens() {
    g_pageOn = false;
    if (!ready()) return;
    static Worn worn[512];
    const int n = readWorn(ws::me(), worn, 512);
    if (n <= 0) return;
    g_pageWorn.clear(), g_fresh.clear();
    for (int i = 0; i < n; i++) g_pageWorn.push_back(worn[i].item);
    g_pageOn = true;
    if (cfg::ownWorn) autoadd::wearing(g_pageWorn.data(), n, "the page opens");
}

bool headsIn() { return g_headsTold == 1; }
void onUnload(bool processExit) {
    if (processExit) return;
    g_vestRecord = nullptr;
    g_itemRecord = nullptr;
    g_markInv = 0;
    g_unmarkedInv = 0;
    if (overhook::g_keep && g_getItem) MH_DisableHook(reinterpret_cast<uint8_t*>(g_base + kGetItem));
    if (g_savedJump.on || g_savedPush.on)
        ws::log("saved outfits: unload: the game's check %s", savedBack() ? "put back" : "NOT put back");
    bool heads = false;
    for (const auto& p : g_heads) heads = heads || p.on;
    if (heads) ws::log("mannequin heads: unload: the game's rule %s", headsBack(scriptcode::shared()) ? "put back" : "NOT put back");
    if (g_bags[0].on || g_bags[1].on) ws::log("bags: unload: the game's list %s", bagsBack(scriptcode::shared()) ? "put back" : "NOT put back");
    if (g_helmet.on) ws::log("helmets: unload: the game's rule %s", scriptcode::restoreOurs(scriptcode::gamemodes(), g_helmet) ? "put back" : "NOT put back");
    underskirt::unload();
    takeoffbare::unload();
    if (g_vestOff.on || g_storeKeeps.on) {
        const uint64_t program = scriptcode::shared();
        const bool tile = storeRules(program), rule = vestOffBack(program);
        ws::log("a worn vest can be taken off: unload: the game's rule %s", tile && rule ? "put back" : "NOT put back");
    }
    bool wear = false;
    for (const auto& p : g_wear) wear = wear || p.on;
    if (wear) ws::log("an owned vest can be chosen: unload: the game's rule %s", wearBack(scriptcode::shared()) ? "put back" : "NOT put back");
    if (g_vests[0].on || g_vests[1].on || g_vests[2].on)
        ws::log("bought vests stay owned: unload: the game's rule %s", vestsBack(scriptcode::shared()) ? "put back" : "NOT put back");
    for (Rule* r : {&g_refillRule, &g_takeOffRule, &g_armourRule, &g_cameraRule, &g_emptyRule})
        if (r->code.on) ws::log("%s: unload: the game's rule %s", r->name, scriptcode::restoreOurs(scriptcode::shared(), r->code) ? "put back" : "NOT put back");
}
}
