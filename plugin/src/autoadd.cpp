// Wardrobe Studio: automatic add. All rights reserved.

#include "autoadd.h"

#include <algorithm>
#include <cstdio>
#include <cstring>
#include <unordered_map>
#include <unordered_set>

#include "broughtalong.h"
#include "common.h"
#include "config.h"
#include "packcheck.h"
#include "ui.h"

namespace {
constexpr uint64_t INV_ID_FROM_PED = 0x5C09919CEC2DCB5Dull;
constexpr uint64_t INV_COUNT_ITEMID = 0x0368842118780FA2ull;
constexpr uint64_t INV_ADD_BY_GUID = 0x89A26B655BE4EE2Cull;
constexpr uint64_t INV_ROOT_GUID = 0x3A4F8A203A40DC55ull;
constexpr uint64_t INV_GUID_FROM_ITEMID = 0xE7A37576779202C1ull;
constexpr uint64_t INV_FIND_GUID_AT_SLOT = 0x1CBF7518D855D957ull;
constexpr uint64_t ITEM_PATHSET = 0xCEE738C70BBAD317ull;
constexpr uint64_t ITEM_FITS_COUNT = 0x403064B9D68F2E29ull;
constexpr uint64_t ITEM_FITS_INFO = 0x9312AD9E88DEF3EBull;
constexpr uint64_t ITEM_INFO = 0x4023EC4D016F5443ull;
constexpr uint64_t INV_CHILDREN_IN_SLOT = 0x60C53ABAFCC11B47ull;
constexpr uint64_t kRequestType = 0xD21B3990DF027728ull;
constexpr uint32_t kDefault = 0xE4DF46D5u, kPurchase = 0xB17844B4u, kWardrobe = 0x350BCC77u, kSlotWardrobe = 0x3DABBFA7u;
constexpr uint32_t kSlotShared = 0x1B69504Du;

constexpr uint32_t kWardrobeSlots[] = {0x7B3AF719, 0x025DD593, 0x022BD537, 0x85FC2386, 0xF3C4B861, 0x2D09B655,
    0xA037E99F, 0x106D71BA, 0x74B680FB, 0x3EDC3C10, 0x01ADD2EE, 0x75EB6957, 0x0C065C44, 0xA94CDCC3, 0x9FD13851,
    0x671DF70D, 0x259C49AF};

constexpr uint64_t kScanEvery = 5000, kRetryAfter = 60000;
constexpr int kMaxPerTick = 32;
constexpr int kLogEvery = 1000;
constexpr int kProgressFrom = 20;
constexpr size_t kScanPerTick = 150;
constexpr int kLogFirst = 20;
constexpr int kMaxFails = 4;

struct alignas(16) Guid { uint64_t a = 0, b = 0; bool null() const { return !a && !b; } };
struct Piece { uint32_t id; char who; bool game = false; uint64_t tried = 0; int fails = 0; int sent = 0; bool reported = false; };
std::vector<Piece> g_pieces;
std::vector<Piece> g_unlisted;
std::vector<size_t> g_queue, g_found;
size_t g_scanAt = 0;
char g_scanWho = 0;
int g_notKept = 0;
int g_ownedInPass = 0, g_listedInPass = 0;
int g_ownedLogged = -1;
char g_ownedLoggedWho = 0;
uint64_t g_nextScan;
int g_addedInRun;

struct Run {
    int total = 0, done = 0, refused = 0, nextLog = kLogEvery;
    uint64_t start = 0, ticks = 0, lastPace = 0, logAt = 0, logTicks = 0;
    double credit = 0, callMs = 0, callMax = 0, callMsAll = 0;
    int calls = 0, callsAll = 0;
    std::string who;
};
Run g_run;
LARGE_INTEGER g_qpf;
double msSince(const LARGE_INTEGER& a) {
    LARGE_INTEGER b;
    QueryPerformanceCounter(&b);
    return g_qpf.QuadPart ? double(b.QuadPart - a.QuadPart) * 1000.0 / double(g_qpf.QuadPart) : 0.0;
}

std::string thousands(int n) {
    std::string s = std::to_string(n);
    for (int i = int(s.size()) - 3; i > 0; i -= 3) s.insert(size_t(i), ",");
    return s;
}
bool g_parentLogged;

alignas(16) uint8_t g_typeInfo[0x40];
alignas(16) uint8_t g_request[0x60];

int32_t count(int32_t inv, uint32_t item) {
    const int32_t a = vh::invoke<int32_t>(INV_COUNT_ITEMID, (uint64_t)(int64_t)inv, (uint64_t)item, (uint64_t)0);
    return a > 0 ? a : vh::invoke<int32_t>(INV_COUNT_ITEMID, (uint64_t)(int64_t)inv, (uint64_t)item, (uint64_t)1);
}

Guid wardrobeParent(int32_t inv) {
    Guid g, root, old;
    const bool ok = vh::invoke<bool>(INV_FIND_GUID_AT_SLOT, (uint64_t)(int64_t)inv, (uint64_t)4, reinterpret_cast<uint64_t>(&g));
    vh::invoke<void>(INV_ROOT_GUID, (uint64_t)(int64_t)inv, reinterpret_cast<uint64_t>(&root));
    vh::invoke<bool>(INV_GUID_FROM_ITEMID, (uint64_t)(int64_t)inv, reinterpret_cast<uint64_t>(&root), (uint64_t)kWardrobe,
                     (uint64_t)kSlotWardrobe, reinterpret_cast<uint64_t>(&old));
    if (!g_parentLogged) {
        g_parentLogged = true;
        ws::log("autoadd: wardrobe item: at slot 4 %s %016llX %016llX, by item lookup %016llX %016llX (%s)", ok ? "ok" : "NOT FOUND",
                (unsigned long long)g.a, (unsigned long long)g.b, (unsigned long long)old.a, (unsigned long long)old.b,
                g.a == old.a && g.b == old.b ? "same" : "DIFFERENT");
    }
    if (!ok || g.null()) return old;
    return g;
}

uint32_t slotFor(uint32_t item) {
    alignas(16) uint8_t info[0x40] = {};
    if (!vh::invoke<bool>(ITEM_INFO, (uint64_t)item, reinterpret_cast<uint64_t>(info), (uint64_t)0)) return 0;
    uint32_t cls; memcpy(&cls, info + 4, 4);
    const int n = cls ? vh::invoke<int32_t>(ITEM_FITS_COUNT, (uint64_t)cls, (uint64_t)0) : 0;
    uint32_t known = 0, own = 0;
    for (int i = 0; i < n && i < 16; i++) {
        alignas(16) uint64_t out[16] = {};
        if (!vh::invoke<bool>(ITEM_FITS_INFO, (uint64_t)cls, (uint64_t)i, reinterpret_cast<uint64_t>(out), (uint64_t)0)) continue;
        const uint32_t slot = (uint32_t)out[0];
        if (!own && slot != kSlotShared) own = slot;
        for (uint32_t k : kWardrobeSlots) if (k == slot && !known) known = slot;
    }
    return known ? known : own;
}

uint64_t callAdd(int32_t inv, uint32_t item, uint32_t slot, int32_t pathset, const Guid& parent, bool* faulted) {
    memset(g_typeInfo, 0, sizeof g_typeInfo);
    memcpy(g_typeInfo + 0x10, &kRequestType, 8);
    memset(g_request, 0, sizeof g_request);
    const uint64_t ti = reinterpret_cast<uint64_t>(g_typeInfo);
    const int32_t qty = 1;
    memcpy(g_request + 0x00, &ti, 8);
    memcpy(g_request + 0x08, &kPurchase, 4);
    memcpy(g_request + 0x10, &kWardrobe, 4);
    memcpy(g_request + 0x24, &item, 4);
    memcpy(g_request + 0x28, &qty, 4);
    memcpy(g_request + 0x2C, &parent, 16);
    memcpy(g_request + 0x3C, &slot, 4);
    memcpy(g_request + 0x40, &pathset, 4);
    *faulted = false;
    __try {
        return vh::invoke<uint64_t>(INV_ADD_BY_GUID, (uint64_t)(int64_t)inv, reinterpret_cast<uint64_t>(g_request));
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        *faulted = true;
        return 0;
    }
}

bool g_slotsLogged;

void logSlots(int32_t inv) {
    static const uint32_t more[] = {0x31EF8D0C, 0x1078A25F, 0x5F8D7725, kSlotShared};
    Guid parent = wardrobeParent(inv);
    if (parent.null()) return;
    char line[1024]; int at = 0, total = 0;
    auto one = [&](uint32_t slot) {
        const int n = vh::invoke<int32_t>(INV_CHILDREN_IN_SLOT, (uint64_t)(int64_t)inv, reinterpret_cast<uint64_t>(&parent), (uint64_t)slot);
        if (n > 0) total += n;
        if (at < 960) at += snprintf(line + at, sizeof line - at, " %08X=%d", slot, n);
    };
    for (uint32_t k : kWardrobeSlots) one(k);
    for (uint32_t k : more) one(k);
    ws::log("autoadd: wardrobe pieces per slot (total %d):%s", total, line);
}

constexpr uint64_t KIT_EXISTS = 0xE1E167B6AC1CD34Eull;

constexpr uint64_t UNLOCK_VALID = 0xA690DB2A8556E584ull;
constexpr uint64_t UNLOCK_VISIBLE = 0x8A50F6947A775EB4ull;
constexpr uint64_t UNLOCK_UNLOCKED = 0x49FBF18A3B499F38ull;
constexpr uint64_t kUnlockPoolPtr = 0x7BD5E38;
int g_auditNoUnlock = 0, g_auditHidden = 0;

bool unlockPool(uint32_t* size, uint32_t* used) {
    const uint64_t base = reinterpret_cast<uint64_t>(getGameBase());
    if (!base) return false;
    __try {
        const uint8_t* pool = *reinterpret_cast<uint8_t* const*>(base + kUnlockPoolPtr);
        if (!pool) return false;
        *size = *reinterpret_cast<const uint32_t*>(pool + 0x0C);
        *used = *reinterpret_cast<const uint32_t*>(pool + 0x10);
        return true;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
std::vector<size_t> g_audit;
size_t g_auditAt = 0;
bool g_auditWanted = true;
FILE* g_auditFile = nullptr;
char g_auditWho = 0;
int g_auditN = 0, g_auditNotIn = 0, g_auditOther = 0, g_auditNoKit = 0;

bool inWardrobe(int32_t inv, const Guid& parent, uint32_t item, uint32_t slot) {
    alignas(16) Guid out;
    Guid p = parent;
    return vh::invoke<bool>(INV_GUID_FROM_ITEMID, (uint64_t)(int64_t)inv, reinterpret_cast<uint64_t>(&p), (uint64_t)item,
                            (uint64_t)slot, reinterpret_cast<uint64_t>(&out)) && !out.null();
}

void auditSlice(int32_t inv, char w) {
    if (g_auditWho != w) {
        if (g_auditFile) fclose(g_auditFile);
        g_auditFile = nullptr; g_audit.clear(); g_auditAt = 0; g_auditWho = w;
    }
    if (g_audit.empty() && g_auditAt == 0) {
        for (size_t i = 0; i < g_pieces.size(); i++) if (g_pieces[i].who == w || g_pieces[i].who == '?') g_audit.push_back(i);
        g_auditFile = _wfopen((ws::moduleDir() + L"WardrobeStudio_notshown.txt").c_str(), L"w");
        g_auditN = g_auditNotIn = g_auditOther = g_auditNoKit = 0;
        g_auditNoUnlock = g_auditHidden = 0;
        uint32_t poolSize = 0, poolUsed = 0;
        if (unlockPool(&poolSize, &poolUsed)) ws::log("autoadd: unlock flag pool (game+0x7BD5E38): size %u, used %u", poolSize, poolUsed);
        else ws::log("autoadd: unlock flag pool not readable");
        ws::log("autoadd: page check started: %d pieces of %c", (int)g_audit.size(), w);
    }
    const Guid parent = wardrobeParent(inv);
    for (size_t k = 0; k < kScanPerTick && g_auditAt < g_audit.size(); k++, g_auditAt++) {
        const Piece& p = g_pieces[g_audit[g_auditAt]];
        const int32_t n = count(inv, p.id);
        const bool uValid = vh::invoke<bool>(UNLOCK_VALID, (uint64_t)p.id, (uint64_t)0);
        const bool uVisible = vh::invoke<bool>(UNLOCK_VISIBLE, (uint64_t)p.id, (uint64_t)0);
        if (!uValid) g_auditNoUnlock++;
        if (!uVisible) g_auditHidden++;
        if ((!uValid || !uVisible) && g_auditFile)
            fprintf(g_auditFile, "%08X %c store unlockentry %d visible %d count %d\n", p.id, p.who, uValid ? 1 : 0, uVisible ? 1 : 0, n);
        if (n <= 0) continue;
        g_auditN++;
        const uint32_t slot = slotFor(p.id);
        const bool in = !parent.null() && slot && inWardrobe(inv, parent, p.id, slot);
        uint32_t other = 0;
        if (!in && !parent.null())
            for (uint32_t s : kWardrobeSlots) if (s != slot && inWardrobe(inv, parent, p.id, s)) { other = s; break; }
        alignas(16) uint8_t info[0x40] = {};
        uint32_t kit = 0;
        if (vh::invoke<bool>(ITEM_INFO, (uint64_t)p.id, reinterpret_cast<uint64_t>(info), (uint64_t)0)) memcpy(&kit, info + 0x18, 4);
        const bool kitOk = kit && vh::invoke<bool>(KIT_EXISTS, (uint64_t)0, (uint64_t)kit);
        if (in && kitOk) continue;
        if (!in) g_auditNotIn++;
        if (other) g_auditOther++;
        if (!kitOk) g_auditNoKit++;
        if (g_auditFile)
            fprintf(g_auditFile, "%08X %c count %d slot %08X inwardrobe %d otherslot %08X kit %08X kitexists %d\n", p.id, p.who,
                    n, slot, in ? 1 : 0, other, kit, kitOk ? 1 : 0);
    }
    if (g_auditAt < g_audit.size()) return;
    if (g_auditFile) { fclose(g_auditFile); g_auditFile = nullptr; }
    ws::log("autoadd: page check done for %c: %d owned; %d NOT in the wardrobe at their slot (%d of them at another wardrobe "
            "slot), %d with no kit in the kit store; list in WardrobeStudio_notshown.txt",
            w, g_auditN, g_auditNotIn, g_auditOther, g_auditNoKit);
    ws::log("autoadd: store check done for %c: %d of the listed pieces have NO unlock entry, %d are not visible "
            "(a store grid hides them); lines \"store\" in WardrobeStudio_notshown.txt", w, g_auditNoUnlock, g_auditHidden);
    g_audit.clear(); g_auditAt = 0; g_auditWanted = false;
}

constexpr uint64_t kUnlockMgrPtr = 0xA922F90;
constexpr uint64_t kUnlockFindRva = 0x93E950;
constexpr uint8_t kUnlockFindSig[] = {0x56, 0x57, 0x53, 0x48, 0x83, 0xEC, 0x20, 0x48, 0x8D, 0x71, 0x28, 0x48, 0x89, 0xCB, 0x89, 0xD7};
constexpr uint8_t kUnlockVisible = 0x04, kUnlockBits = 0x0E, kUnlockDefault = 0x80;
constexpr size_t kUnlockPerTick = 1000;
constexpr uint64_t kUnlockEvery = 2000;
int g_unlockState = 0;
size_t g_unlockAt = 0;
int g_unlockSet = 0, g_unlockLogged = 0;
uint64_t g_unlockNext = 0;

bool unlockCodeOk(uint64_t base) {
    __try {
        return memcmp(reinterpret_cast<const void*>(base + kUnlockFindRva), kUnlockFindSig, sizeof kUnlockFindSig) == 0;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}

int unlockOne(uint64_t base, uint32_t id, uint8_t* before, uint8_t bits = kUnlockBits) {
    __try {
        const uint64_t mgr = *reinterpret_cast<const uint64_t*>(base + kUnlockMgrPtr);
        if (!mgr) return 0;
        volatile uint8_t* flag = reinterpret_cast<uint8_t* (*)(uint64_t, uint32_t)>(base + kUnlockFindRva)(mgr, id);
        if (!flag) return 0;
        const uint8_t old = *flag;
        if ((old & bits) == bits) return 0;
        *before = old;
        *flag = uint8_t(old | bits | ((old & kUnlockBits) ? 0 : kUnlockDefault));
        return 1;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return -1; }
}

int unlockRead(uint64_t base, uint32_t id, uint8_t* out) {
    __try {
        const uint64_t mgr = *reinterpret_cast<const uint64_t*>(base + kUnlockMgrPtr);
        const uint8_t* flag = mgr ? reinterpret_cast<uint8_t* (*)(uint64_t, uint32_t)>(base + kUnlockFindRva)(mgr, id) : nullptr;
        if (!flag) return 0;
        *out = *flag;
        return 1;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return -1; }
}

uint8_t* unlockFind(uint64_t base, uint32_t id) {
    __try {
        const uint64_t mgr = *reinterpret_cast<const uint64_t*>(base + kUnlockMgrPtr);
        return mgr ? reinterpret_cast<uint8_t* (*)(uint64_t, uint32_t)>(base + kUnlockFindRva)(mgr, id) : nullptr;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return nullptr; }
}

std::vector<uint32_t> g_outfits;
size_t g_outfitAt = 0;
int g_outfitNone = 0, g_outfitHidden = 0, g_outfitSet = 0, g_outfitTold = -1;

constexpr uint32_t kSalonLooks[] = {
#include "salonlooks.inc"
};
size_t g_salonAt = 0;
int g_salonSet = 0;

constexpr uint32_t kSignature[] = {
#include "signature.inc"
};
bool signatures(uint64_t base) {
    int set = 0;
    bool shut = false;
    for (const uint32_t id : kSignature) {
        uint8_t before = 0;
        const int r = unlockOne(base, id, &before);
        if (r < 0) { g_unlockState = -1; ws::log("signature styles: FAULT (caught) at %08X: off until restart", id); return false; }
        set += r, shut |= r && id == kSignature[0];
    }
    if (set) ws::log("signature styles: %d opened%s (not written to the save)", set, shut ? ", the Signature tabs were shut" : "");
    return true;
}

bool salonSlice(uint64_t base) {
    for (size_t k = 0; k < kUnlockPerTick && g_salonAt < std::size(kSalonLooks); k++, g_salonAt++) {
        uint8_t before = 0;
        const int r = unlockOne(base, kSalonLooks[g_salonAt], &before);
        if (r < 0) { g_unlockState = -1; ws::log("salon looks: FAULT (caught) at %08X: off until restart", kSalonLooks[g_salonAt]); return false; }
        g_salonSet += r;
    }
    if (g_salonAt < std::size(kSalonLooks)) return false;
    if (g_salonSet) ws::log("salon looks: %d of ours were hidden by the save and show again (of %d)", g_salonSet, (int)std::size(kSalonLooks));
    g_salonAt = 0, g_salonSet = 0;
    return true;
}

bool outfitSlice(uint64_t base) {
    for (size_t k = 0; k < kUnlockPerTick && g_outfitAt < g_outfits.size(); k++, g_outfitAt++) {
        const uint32_t id = g_outfits[g_outfitAt];
        uint8_t flags = 0, before = 0;
        const int r = unlockRead(base, id, &flags);
        if (r < 0) { g_unlockState = -1; ws::log("outfits: FAULT (caught) at %08X: off until restart", id); return false; }
        if (!r) { g_outfitNone++; continue; }
        if (!(flags & kUnlockVisible)) g_outfitHidden++;
        if (unlockOne(base, id, &before) == 1) {
            g_outfitSet++;
            if (g_outfitSet <= 40) ws::detail("outfits: %08X flags %02X -> unlocked", id, before);
        }
    }
    if (g_outfitAt < g_outfits.size()) return false;
    const int sum = g_outfitNone * 10000 + g_outfitSet;
    if (!g_outfits.empty() && (g_outfitSet || sum != g_outfitTold))
        ws::log("outfits: %d of ours checked: %d without an unlock entry, %d were hidden, %d unlocked now (not written to the save)",
                (int)g_outfits.size(), g_outfitNone, g_outfitHidden, g_outfitSet);
    g_outfitTold = g_outfitNone * 10000;
    g_outfitAt = 0; g_outfitNone = g_outfitHidden = g_outfitSet = 0;
    return true;
}

void unlockPass() {
    if (g_unlockState < 0 || (g_unlockAt == 0 && ws::now() < g_unlockNext)) return;
    const uint64_t base = reinterpret_cast<uint64_t>(getGameBase());
    if (!g_unlockState) {
        g_unlockState = base && getGameVersion() == ws::kGameBuild && unlockCodeOk(base) ? 1 : -1;
        if (g_unlockState < 0) { ws::log("unlock: not game build 1.0.2.1: the game's locked story clothes stay locked"); return; }
    }
    for (size_t k = 0; k < kUnlockPerTick && g_unlockAt < g_pieces.size(); k++, g_unlockAt++) {
        uint8_t before = 0;
        const int r = unlockOne(base, g_pieces[g_unlockAt].id, &before);
        if (r < 0) { g_unlockState = -1; ws::log("unlock: FAULT (caught) at %08X: off until restart", g_pieces[g_unlockAt].id); return; }
        if (!r) continue;
        g_unlockSet++;
        if (g_unlockLogged < 200) { g_unlockLogged++; ws::detail("unlock: %08X flags %02X -> unlocked", g_pieces[g_unlockAt].id, before); }
    }
    if (g_unlockAt < g_pieces.size()) return;
    if (!g_salonAt && !outfitSlice(base)) return;
    if (!salonSlice(base)) return;
    if (!signatures(base)) return;
    if (g_unlockSet) ws::log("unlock: %d locked pieces of our outfits unlocked (not written to the save)", g_unlockSet);
    g_unlockAt = 0, g_unlockSet = 0;
    g_unlockNext = ws::now() + kUnlockEvery;
}

bool g_off;

void addOne(int32_t inv, Piece& p) {
    p.tried = ws::now();
    const uint32_t slot = slotFor(p.id);
    const int32_t pathset = vh::invoke<int32_t>(ITEM_PATHSET, (uint64_t)p.id, (uint64_t)kDefault, (uint64_t)0);
    const Guid parent = wardrobeParent(inv);
    if (!slot || pathset == -1 || pathset == 0 || parent.null()) {
        p.fails++;
        ws::log("autoadd: %08X not added: slot %08X pathset %08X wardrobe item %s", p.id, slot, (uint32_t)pathset, parent.null() ? "missing" : "ok");
        return;
    }
    bool faulted = false;
    LARGE_INTEGER t0;
    QueryPerformanceCounter(&t0);
    const uint64_t req = callAdd(inv, p.id, slot, pathset, parent, &faulted);
    const double ms = msSince(t0);
    g_run.callMs += ms, g_run.callMsAll += ms, g_run.calls++, g_run.callsAll++;
    g_run.callMax = std::max(g_run.callMax, ms);
    if (faulted) { g_off = true; ws::log("autoadd: the add of %08X FAULTED (caught): automatic add is off until restart", p.id); return; }
    if (!req) p.fails++, g_run.refused++;
    else { g_addedInRun++; p.sent++; }
    if (!req || g_addedInRun <= kLogFirst) (req ? ws::detail : ws::log)("autoadd: %08X slot %08X -> request 0x%llX", p.id, slot, (unsigned long long)req);
}
}

namespace autoadd {
void load() {
    g_pieces.clear(); g_unlisted.clear(); g_queue.clear(); g_found.clear(); g_scanAt = 0; g_slotsLogged = false;
    g_audit.clear(); g_auditAt = 0; g_auditWanted = true; g_auditWho = 0;
    g_unlockAt = 0; g_unlockSet = 0;
    g_outfits.clear(); g_outfitAt = 0; g_outfitNone = g_outfitHidden = g_outfitSet = 0; g_outfitTold = -1;
    if (FILE* o = _wfopen((ws::moduleDir() + L"WardrobeStudio_outfits.txt").c_str(), L"r")) {
        char key[64];
        while (fgets(key, sizeof key, o)) { unsigned id = 0; if (sscanf(key, "%x", &id) == 1 && id) g_outfits.push_back(id); }
        fclose(o);
        ws::log("outfits: %d of ours listed", (int)g_outfits.size());
    } else ws::log("outfits: no WardrobeStudio_outfits.txt: hidden outfits stay hidden");
    FILE* f = _wfopen((ws::moduleDir() + L"WardrobeStudio_added.txt").c_str(), L"r");
    if (!f) { ws::log("autoadd: no WardrobeStudio_added.txt: nothing to add"); return; }
    char line[128];
    std::unordered_set<uint32_t> seen;
    while (fgets(line, sizeof line, f)) {
        unsigned id = 0, like = 0; char c = '?', tag = 0;
        if (sscanf(line, "%x %x %c %c", &id, &like, &c, &tag) < 1 || !id) continue;
        if (seen.insert(id).second) g_pieces.push_back({id, c, tag == 'g'});
    }
    fclose(f);
    const int games = (int)std::count_if(g_pieces.begin(), g_pieces.end(), [](const Piece& p) { return p.game; });

    int given = 0;
    if (FILE* nk = _wfopen((ws::moduleDir() + L"WardrobeStudio_notkept.txt").c_str(), L"r")) {
        std::unordered_set<uint32_t> no;
        while (fgets(line, sizeof line, nk)) { unsigned id = 0; if (sscanf(line, "%x", &id) == 1 && id) no.insert(id); }
        fclose(nk);
        for (Piece& p : g_pieces) if (no.count(p.id)) { p.sent = 2; p.reported = true; given++; }
    }
    ws::log("autoadd: %d pieces listed, %d of them with a price (given only when worn), %d given up earlier (not kept by the game)",
            (int)g_pieces.size(), games, given);
    g_nextScan = ws::now() + 8000;
    QueryPerformanceFrequency(&g_qpf);
    g_run = Run{};
    if (cfg::autoAddEnabled)
        ws::log("autoadd: ON ([AutoAdd] enabled = 1, test setting): every listed piece is made owned; pace %d pieces a "
                "second ([AutoAdd] per_second; 20 is the tested pace)", cfg::autoAddPerSecond);
    else
        ws::log("autoadd: off ([AutoAdd] enabled = 0): nothing is added; pieces are taken for $0 on the Wardrobe page");
    g_ownedLogged = -1; g_ownedLoggedWho = 0;
}

Piece* unlisted(uint32_t item, uint32_t cls) {
    if (cls == 0x47D7C9DAu || cls == 0x851EBBD3u || cls == 0x3D13303Bu) return nullptr;
    for (Piece& p : g_unlisted) if (p.id == item) return &p;
    const uint32_t slot = slotFor(item);
    if (std::find(std::begin(kWardrobeSlots), std::end(kWardrobeSlots), slot) == std::end(kWardrobeSlots)) return nullptr;
    g_unlisted.push_back({item, '?', true});
    return &g_unlisted.back();
}

bool keptLocked(uint32_t item) {
    return !vh::invoke<bool>(UNLOCK_VISIBLE, (uint64_t)item, (uint64_t)0) || !vh::invoke<bool>(UNLOCK_UNLOCKED, (uint64_t)item, (uint64_t)0);
}

static void look(const unsigned* items, int n, const char* why, bool (*priced)(unsigned), bool atWardrobe) {
    const Ped me = ws::me();
    if (g_off || g_pieces.empty() || !g_queue.empty() || !ws::exists(me)) return;
    const std::string who = ws::who(me);
    const char w = who == "Jason" ? 'j' : who == "Lucia" ? 'l' : 0;
    const int32_t inv = vh::invoke<int32_t>(INV_ID_FROM_PED, me);
    if (!w || inv == -1 || inv == 0) return;
    const uint64_t base = reinterpret_cast<uint64_t>(getGameBase()), t = ws::now();
    for (int i = 0; i < n && !g_off; i++) {
        const uint32_t item = items[i];
        alignas(16) uint8_t info[0x40] = {};
        if (!vh::invoke<bool>(ITEM_INFO, (uint64_t)item, reinterpret_cast<uint64_t>(info), (uint64_t)0)) continue;
        if (count(inv, item) > 0) {
            if (g_unlockState != 1 || vh::invoke<bool>(UNLOCK_VISIBLE, (uint64_t)item, (uint64_t)0)) continue;
            uint8_t before = 0;
            if (unlockOne(base, item, &before, kUnlockVisible) == 1)
                ws::log("own worn: %08X is owned but hidden (flags %02X): made visible, so the outfit can be saved", item, before);
            continue;
        }
        const auto at = std::find_if(g_pieces.begin(), g_pieces.end(), [&](const Piece& p) { return p.id == item; });
        uint32_t cls; memcpy(&cls, info + 4, 4);
        if (Piece* const piece = at != g_pieces.end() ? &*at : unlisted(item, cls)) {
            Piece& p = *piece;
            if (atWardrobe && at == g_pieces.end() && !broughtalong::is(item) && keptLocked(item)) {
                static std::unordered_set<uint32_t> told;
                if (told.size() < 100 && told.insert(item).second)
                    ws::log("own worn: %08X is worn (%s) but not owned, and NOT given: the game keeps it locked. An outfit with it can't be saved", item, why);
                continue;
            }

            if (!broughtalong::give(item, p.game, priced)) {
                static std::unordered_set<uint32_t> told;
                if (told.size() < 100 && told.insert(item).second)
                    ws::log("own worn: %08X is worn (%s) but not owned, and NOT given: put on in here, not worn on the way in. Opening a wardrobe of the game gives it", item, why);
                continue;
            }
            if ((p.who == w || p.who == '?') && p.sent < 2 && p.fails < kMaxFails && t - p.tried > 10000) {
                addOne(inv, p);
                g_addedInRun = 0;
                ws::log("own worn: %08X is worn but was not owned (%s): added to the wardrobe", item, why);
            }
        }
    }
}

void wearing(const unsigned* items, int n, const char* why, bool (*priced)(unsigned)) { look(items, n, why, priced, false); }
void atWardrobe(const unsigned* items, int n) { look(items, n, "a wardrobe opens", nullptr, true); }

unsigned char* unlockFlag(unsigned item) {
    const uint64_t base = reinterpret_cast<uint64_t>(getGameBase());
    if (g_unlockState < 0 || !base || getGameVersion() != ws::kGameBuild || (!g_unlockState && !unlockCodeOk(base))) return nullptr;
    return unlockFind(base, item);
}
bool owned(unsigned item) {
    const int32_t inv = vh::invoke<int32_t>(INV_ID_FROM_PED, ws::me());
    return inv != -1 && inv != 0 && count(inv, item) > 0;
}
bool running() { return !g_queue.empty() && g_run.total > 0; }
bool clothesLoaded() {
    static bool yes = false;
    if (yes) return true;
    std::vector<uint32_t> ours;
    for (const Piece& p : g_pieces) if (!p.game) ours.push_back(p.id);
    return yes = packcheck::loaded(ours.size(), [&](size_t i) {
        alignas(16) uint8_t info[0x40] = {};
        return vh::invoke<bool>(UNLOCK_VALID, (uint64_t)ours[i], (uint64_t)0) || vh::invoke<bool>(ITEM_INFO, (uint64_t)ours[i], reinterpret_cast<uint64_t>(info), (uint64_t)0);
    });
}
void checkPage() { if (!g_auditWanted && g_audit.empty()) g_auditWanted = true; }
int percent() { return g_run.total > 0 ? std::clamp(g_run.done * 100 / g_run.total, 0, 99) : 0; }

void tick() {
    if (g_pieces.empty()) return;
    const uint64_t t = ws::now();
    const Ped me = ws::me();
    if (!ws::exists(me)) return;
    unlockPass();
    if (g_off) return;
    const std::string who = ws::who(me);
    const char w = who == "Jason" ? 'j' : who == "Lucia" ? 'l' : 0;
    if (!w) {
        if (!g_queue.empty()) ws::log("autoadd: stopped at %d of %d: the character is not Jason or Lucia", g_run.done, g_run.total);
        if (!g_queue.empty()) ui::progressEnd();
        g_queue.clear(); g_found.clear(); g_scanAt = 0; g_run = Run{};
        return;
    }
    const int32_t inv = vh::invoke<int32_t>(INV_ID_FROM_PED, me);
    if (inv == -1 || inv == 0) return;
    if (!g_queue.empty()) {
        Run& r = g_run;
        r.ticks++;

        const uint64_t dt = r.lastPace ? std::min<uint64_t>(t - r.lastPace, 250) : 50;
        r.lastPace = t;
        const double rate = double(cfg::autoAddPerSecond);
        r.credit = std::min(r.credit + double(dt) * rate / 1000.0, std::max(1.0, rate / 10.0));
        int n = std::min(int(r.credit), kMaxPerTick);
        r.credit -= double(n);
        while (n-- > 0 && !g_queue.empty() && !g_off) {
            Piece& p = g_pieces[g_queue.back()];
            g_queue.pop_back();
            r.done++;
            if ((p.who == w || p.who == '?') && count(inv, p.id) <= 0) addOne(inv, p);
        }
        if (g_off) g_queue.clear();
        const double secs = double(t - r.start) / 1000.0;
        if (r.done >= r.nextLog && !g_queue.empty()) {
            const double part = double(t - r.logAt) / 1000.0;
            ws::log("autoadd: %d / %d done for %s after %.0f s (%.1f a second); add call %.2f ms on average, %.2f ms at most; "
                    "%.1f frames a second since the last line",
                    r.done, r.total, r.who.c_str(), secs, secs > 0 ? r.done / secs : 0.0, r.calls ? r.callMs / r.calls : 0.0,
                    r.callMax, part > 0 ? double(r.ticks - r.logTicks) / part : 0.0);
            r.nextLog += kLogEvery, r.logAt = t, r.logTicks = r.ticks, r.callMs = 0, r.callMax = 0, r.calls = 0;
        }
        if (!g_queue.empty()) {
            if (r.total >= kProgressFrom) {
                const std::string all = thousands(r.total);
                std::string wide = all;
                for (char& c : wide) if (c >= '0' && c <= '9') c = '8';
                ui::progress(ws::fmt("Leonida Outfitters: Adding pieces %s / %s", thousands(r.done).c_str(), all.c_str()),
                             float(r.done) / float(r.total),
                             ws::fmt("Leonida Outfitters: Adding pieces %s / %s", wide.c_str(), all.c_str()));
            }
            return;
        }
        ui::progressEnd();
        ws::log("autoadd: run done for %s: %d of %d pieces sent, %d refused, in %.0f s (%.1f a second, setting %d); "
                "add call %.2f ms on average; %.1f frames a second during the run%s",
                r.who.c_str(), g_addedInRun, r.total, r.refused, secs, secs > 0 ? r.done / secs : 0.0, cfg::autoAddPerSecond,
                r.callsAll ? r.callMsAll / r.callsAll : 0.0, secs > 0 ? double(r.ticks) / secs : 0.0,
                g_off ? " (stopped: a fault)" : "");
        if (g_addedInRun) {
            ws::log("autoadd: %d pieces sent to %s's wardrobe", g_addedInRun, who.c_str());
            ws::notify("Leonida Outfitters: %s new pieces in your wardrobe", thousands(g_addedInRun).c_str());
            g_addedInRun = 0;
        }
        g_run = Run{};
        return;
    }

    if (cfg::details && g_auditWanted && g_slotsLogged && g_queue.empty()) { auditSlice(inv, w); return; }
    if (g_scanAt == 0 && t < g_nextScan) return;
    if (g_scanWho != w) { g_scanWho = w; g_scanAt = 0; g_found.clear(); g_ownedInPass = g_listedInPass = 0; }
    size_t checked = 0;
    for (; g_scanAt < g_pieces.size() && checked < kScanPerTick; g_scanAt++) {
        Piece& p = g_pieces[g_scanAt];
        if (p.who != w && p.who != '?') continue;
        checked++;
        g_listedInPass++;
        if (count(inv, p.id) > 0) { p.fails = 0; p.tried = 0; p.sent = 0; g_ownedInPass++; continue; }
        if (!cfg::autoAddEnabled || p.game) continue;

        if (p.sent >= 2) {
            if (!p.reported) {
                p.reported = true;
                if (FILE* f = _wfopen((ws::moduleDir() + L"WardrobeStudio_notkept.txt").c_str(), L"a")) {
                    fprintf(f, "%08X %c slot %08X who %c\n", p.id, p.who, slotFor(p.id), w);
                    fclose(f);
                }
                g_notKept++;
            }
            continue;
        }
        if (p.fails >= kMaxFails || (p.tried && t - p.tried < kRetryAfter)) continue;
        g_found.push_back(g_scanAt);
    }
    if (g_scanAt < g_pieces.size()) return;
    g_scanAt = 0;
    g_nextScan = t + kScanEvery;
    if (!cfg::autoAddEnabled && (g_ownedInPass != g_ownedLogged || g_ownedLoggedWho != w)) {
        ws::log("autoadd: off: %s owns %d of the %d listed pieces (nothing added)", who.c_str(), g_ownedInPass, g_listedInPass);
        g_ownedLogged = g_ownedInPass; g_ownedLoggedWho = w;
    }
    g_ownedInPass = g_listedInPass = 0;
    if (g_notKept) { ws::log("autoadd: %d pieces accepted twice but NOT KEPT by the game (WardrobeStudio_notkept.txt); no longer asked", g_notKept); g_notKept = 0; }
    if (!g_found.empty()) {
        ws::log("autoadd: %d pieces to add for %s (%d a second: about %d s)", (int)g_found.size(), who.c_str(),
                cfg::autoAddPerSecond, (int)g_found.size() / cfg::autoAddPerSecond);
        g_run = Run{};
        g_run.total = (int)g_found.size();
        g_run.start = g_run.logAt = t;
        g_run.who = who;
    }
    if (g_found.empty() && !g_slotsLogged) { g_slotsLogged = true; if (cfg::details) logSlots(inv); }
    if (!g_found.empty()) g_slotsLogged = false;
    g_queue.swap(g_found);
    g_found.clear();
}
int markedWorn(int inventory, unsigned item, unsigned* slot) {
    constexpr uint64_t INV_GET_ITEM = 0x3B546F7668FF1710ull;
    *slot = slotFor(item);
    const Guid parent = wardrobeParent(inventory);
    if (parent.null() || !*slot) return -1;
    Guid in = parent, out;
    if (!vh::invoke<bool>(INV_GUID_FROM_ITEMID, (uint64_t)(int64_t)inventory, reinterpret_cast<uint64_t>(&in), (uint64_t)item,
                          (uint64_t)*slot, reinterpret_cast<uint64_t>(&out)) || out.null()) return -1;
    alignas(16) uint8_t data[0x80] = {};
    if (!vh::invoke<bool>(INV_GET_ITEM, (uint64_t)(int64_t)inventory, reinterpret_cast<uint64_t>(&out), reinterpret_cast<uint64_t>(data), (uint64_t)0)) return -1;
    return data[0x28] ? 1 : 0;
}
}
