#pragma once

#include <cmath>
#include <string>

namespace modlogo {

constexpr const char* kReborn = "reborn";
constexpr const char* kWardrobeStudio = "wardrobestudio";
constexpr const char* kAnimMenu = "animmenu";
constexpr const char* kWorldBuilder = "worldbuilder";

inline int sizeAt(int i) { return i < 33 ? 16 + i : i < 57 ? 50 + (i - 33) * 2 : 100 + (i - 57) * 4; }
constexpr int kSizeCount = 33 + 24 + 8;

inline int pick(float wantPx) {
    const int want = int(std::lround(wantPx));
    int best = sizeAt(0);
    for (int i = 0; i < kSizeCount; ++i)
        if (sizeAt(i) <= want) best = sizeAt(i);
    return best;
}

inline float snap(float px) { return std::round(px); }

inline std::wstring file(const std::wstring& dir, const char* key, int px) {
    std::wstring w;
    for (const char* k = key; *k; ++k) w += wchar_t(*k);
    return dir + L"logos\\" + w + L"_" + std::to_wstring(px) + L".png";
}

inline const char* keyOf(const std::string& token) {
    static const char* const kKeys[] = {kReborn, kWardrobeStudio, kAnimMenu, kWorldBuilder};
    if (token.compare(0, 5, "logo:") != 0) return nullptr;
    for (const char* k : kKeys)
        if (token.compare(5, std::string::npos, k) == 0) return k;
    return nullptr;
}

}
