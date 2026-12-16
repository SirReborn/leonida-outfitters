// Wardrobe Studio: payouts stay the game's own. All rights reserved.
// A payout is an award: 1 x cash, times a modifier whose value is the amount. The game links the modifiers to each award's
// item rows when its item files are loaded (0x1EB6880), and adds to what is linked already. Our pack brings second copies
// of those files, so the linking can run twice: the amount is multiplied by itself ($6,250 became $39,062,500). Here every
// modifier linked more than once to a row is put back to once. In the game's own file and in ours no row names one modifier
// twice, so a repeat is always the fault. The same can be read from outside the
// game: tools\re\awardmods.py.
#include "payoutfix.h"

#include "common.h"

#include <algorithm>

namespace payoutfix {
namespace {
constexpr uint32_t kImageSize = 0x0B06D000u;
constexpr uint64_t kAwardsRoot = 0xABB81F8;
constexpr uint32_t kMostLinks = 64;

#pragma pack(push, 1)
struct Row { uint8_t head[0x20]; uint32_t room, links; uint64_t* link; };
struct Award { uint8_t head[0x20]; Row* rows; uint16_t rowCount; uint8_t rest[0x70 - 0x2A]; };
struct Root { uint8_t head[0x18]; Award* awards; uint16_t awardCount; };
#pragma pack(pop)
static_assert(sizeof(Row) == 0x30 && sizeof(Award) == 0x70);

struct Result { uint64_t root; int awards, lists, repeats, odd; bool read; };

Result pass(uint64_t base, bool mend) {
    Result r{};
    __try {
        const Root* root = *reinterpret_cast<Root**>(base + kAwardsRoot);
        if (!root || !root->awards) return r;
        r.root = reinterpret_cast<uint64_t>(root);
        r.awards = root->awardCount;
        for (int a = 0; a < root->awardCount; ++a) {
            const Award& award = root->awards[a];
            for (int i = 0; award.rows && i < award.rowCount; ++i) {
                Row& row = award.rows[i];
                const uint32_t n = row.links;
                if (!n || !row.link) continue;
                if (n > kMostLinks || n > row.room) { ++r.odd; continue; }
                ++r.lists;
                uint64_t once[kMostLinks];
                uint32_t kept = 0;
                for (uint32_t k = 0; k < n; ++k)
                    if (std::find(once, once + kept, row.link[k]) == once + kept) once[kept++] = row.link[k];
                if (kept == n) continue;
                r.repeats += int(n - kept);
                if (!mend) continue;
                for (uint32_t k = 0; k < kept; ++k) row.link[k] = once[k];
                row.links = kept;
            }
        }
        r.read = true;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        r.read = false;
    }
    return r;
}

uint64_t gameBase() {
    static uint64_t base = 0;
    static bool checked = false;
    if (checked) return base;
    const uint64_t at = reinterpret_cast<uint64_t>(getGameBase());
    if (!at) return 0;
    checked = true;
    const auto* nt = reinterpret_cast<IMAGE_NT_HEADERS64*>(at + reinterpret_cast<IMAGE_DOS_HEADER*>(at)->e_lfanew);
    if (getGameVersion() == ws::kGameBuild && nt->OptionalHeader.SizeOfImage == kImageSize) base = at;
    else ws::log("payouts: not checked, this is not game build 1.0.2.1");
    return base;
}
}

void tick() {
    static uint64_t next = 0, rootTold = 0;
    static Result last{};
    const uint64_t t = ws::now();
    if (t < next || !gameBase()) return;
    next = t + 2000;
    const Result look = pass(gameBase(), false);
    if (!look.read) return;
    if (look.repeats) {

        if (look.root != last.root || look.repeats != last.repeats || look.lists != last.lists) {
            last = look;
            next = t + 250;
            return;
        }
        const Result done = pass(gameBase(), true);
        const Result after = pass(gameBase(), false);
        ws::log("payouts: %d modifiers were linked more than once, now once (%d awards, %d lists, left over %d)%s", done.repeats,
                done.awards, done.lists, after.repeats, after.read && !after.repeats ? "" : ": NOT repaired");
        rootTold = look.root;
        if (!after.read || after.repeats) next = t + 30000;
        last = after;
        return;
    } else if (rootTold != look.root) {
        ws::log("payouts: as the game has them (%d awards, %d lists, %d not understood)", look.awards, look.lists, look.odd);
        rootTold = look.root;
    }
    last = look;
}
}
