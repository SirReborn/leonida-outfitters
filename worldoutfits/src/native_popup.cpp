// World outfits (Wardrobe Studio, Immersive version): the game's own message for a new outfit. All rights reserved.
#include "native_popup.h"

#include <windows.h>

#include <cstddef>
#include <cwchar>

#include "nativecaller.h"

namespace {
constexpr uint64_t kPost = 0x808D0C83BECE7ACEull;
constexpr uint64_t kMakeText = 0x2383CE86E9D52467ull;
constexpr uint64_t kTextEmpty = 0x018EAFFAA2C501E5ull;
constexpr uint64_t kLabelExists = 0x8BA6C1B45C849525ull;
constexpr uint64_t kClear = 0x028F05B3DB4CB0FAull;
constexpr int kType = 4;
constexpr uint32_t kStyle = 0xEDE11BCFu;

constexpr uint32_t kCarrier = 0x0BDA2E60u;

struct TypeRecord {
    uint8_t pad0[0x10] = {};
    uint64_t identity = 0;
    uint32_t name = 0;
    uint32_t index = 0;
    const TypeRecord* base = nullptr;
    uint8_t pad1[0x88 - 0x28] = {};
};
static_assert(offsetof(TypeRecord, identity) == 0x10 && offsetof(TypeRecord, name) == 0x18 && offsetof(TypeRecord, index) == 0x1C &&
              offsetof(TypeRecord, base) == 0x20 && sizeof(TypeRecord) == 0x88);

const TypeRecord kBaseRecord{{}, 0x2D23D8780574B656ull, 0xB6F1FDC2u, 0x2CDu, nullptr, {}};
const TypeRecord kMessageRecord{{}, 0x4FD73DEC98DA8461ull, 0x658BC36Bu, 0x508u, &kBaseRecord, {}};
const TypeRecord kStringRecord{{}, 0x2FD4DC6B5F7C57A0ull, 0u, 0x307u, nullptr, {}};

struct Message {
    const TypeRecord* type = &kMessageRecord;
    uint32_t style = kStyle;
    float seconds = 0;
    uint32_t f10 = 0, f14 = 0, f18 = 0;
    uint32_t label = 0;
    uint64_t text = 0;
};
static_assert(offsetof(Message, style) == 8 && offsetof(Message, seconds) == 0xC && offsetof(Message, label) == 0x1C &&
              offsetof(Message, text) == 0x20);

constexpr int kMaxChars = 480;
struct alignas(16) String {
    const TypeRecord* type = &kStringRecord;
    wchar_t chars[kMaxChars + 1] = {};
};
struct alignas(16) Array {
    uint64_t type = 0;
    uint32_t count = 0;
    uint32_t pad = 0;
    uint32_t stride = 8;
    uint8_t pad2[0x14] = {};
    const void* items[1] = {};
};
static_assert(offsetof(Array, count) == 8 && offsetof(Array, stride) == 0x10 && offsetof(Array, items) == 0x28);

const char* g_step = "not used";
uint32_t g_id = 0;

uint64_t cell(const void* p) { return reinterpret_cast<uint64_t>(p); }

bool fill(String& s, const char* utf8) {
    if (!utf8 || !*utf8) return false;
    return MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, utf8, -1, s.chars, kMaxChars + 1) > 1;
}

bool post(uint32_t label, const Array* args, float seconds) {
    __try {
        g_step = "making the text";
        const uint64_t text = vh::invoke<uint64_t>(kMakeText, uint64_t(0), uint64_t(label), cell(args));
        if (!text || vh::invoke<bool>(kTextEmpty, text)) {
            g_step = "no text";
            return false;
        }
        g_step = "posting";
        Message m;
        m.seconds = seconds;
        m.text = text;
        const uint32_t id = vh::invoke<uint32_t>(kPost, cell(&m));
        if (!id) {
            g_step = "refused";
            return false;
        }
        g_id = id;
        g_step = "shown";
        return true;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        g_step = "fault";
        return false;
    }
}
bool labelExists(uint32_t label) {
    __try {
        return vh::invoke<bool>(kLabelExists, uint64_t(label));
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return false;
    }
}
bool postWith(uint32_t label, const char* utf8, float seconds) {
    String s;
    if (!fill(s, utf8)) {
        g_step = "bad words";
        return false;
    }
    Array a;
    a.count = 1;
    a.items[0] = &s;
    return post(label, &a, seconds > 0 ? seconds : 7.5f);
}
}

uint64_t nativeText(const char* utf8) {
    String s;
    if (!labelExists(kCarrier) || !fill(s, utf8)) return 0;
    Array a;
    a.count = 1;
    a.items[0] = &s;
    __try {
        const uint64_t text = vh::invoke<uint64_t>(kMakeText, uint64_t(0), uint64_t(kCarrier), cell(&a));
        return text && !vh::invoke<bool>(kTextEmpty, text) ? text : 0;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return 0;
    }
}

bool nativePopupText(const char* utf8, float seconds) {
    g_id = 0;
    if (!labelExists(kCarrier)) {
        g_step = "no carrier label";
        return false;
    }
    return postWith(kCarrier, utf8, seconds);
}

bool nativePopup(const char* outfitName, float seconds) {
    g_id = 0;
    if (!outfitName || !*outfitName) {
        g_step = "bad words";
        return false;
    }

    if (labelExists(kPopupLabel)) return postWith(kPopupLabel, outfitName, seconds);

    char line[kMaxChars + 1];
    const int n = _snprintf_s(line, _TRUNCATE,
                              "~b~%s~b~ has been added to your wardrobe ~BLIP_AMBIENT_WARDROBE~ Visit your safehouse ~BLIP_STYLE_SAFEHOUSE~ to equip it.",
                              outfitName);
    if (n < 0) {
        g_step = "bad words";
        return false;
    }
    return nativePopupText(line, seconds);
}

const char* nativePopupStep() { return g_step; }
uint32_t nativePopupId() { return g_id; }

void nativePopupClear() {
    if (!g_id) return;
    __try {
        vh::invoke<void>(kClear, uint64_t(kType), uint64_t(g_id));
    } __except (EXCEPTION_EXECUTE_HANDLER) {
    }
    g_id = 0;
}
