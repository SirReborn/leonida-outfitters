// Wardrobe Studio: is there a newer release? The part without network or game (tests/update.cpp). All rights reserved.
#pragma once
#include <string>

namespace updatelogic {
struct Version { int part[3] = {0, 0, 0}; };

inline bool parse(const std::string& text, Version* out) {
    size_t i = !text.empty() && (text[0] == 'v' || text[0] == 'V') ? 1 : 0;
    Version v;
    for (int n = 0; n < 3; ++n) {
        if (n && (i >= text.size() || text[i++] != '.')) return false;
        const size_t from = i;
        for (; i < text.size() && text[i] >= '0' && text[i] <= '9'; ++i) {
            if (i - from >= 5) return false;
            v.part[n] = v.part[n] * 10 + (text[i] - '0');
        }
        if (i == from) return false;
    }
    if (i != text.size()) return false;
    *out = v;
    return true;
}

inline std::string tagOf(const std::string& address) {
    const std::string before = "/releases/tag/";
    const size_t at = address.find(before);
    return at == std::string::npos ? std::string() : address.substr(at + before.size());
}

inline std::string newer(const std::string& address, const std::string& mine) {
    Version there, here;
    if (!parse(tagOf(address), &there) || !parse(mine, &here)) return {};
    for (int n = 0; n < 3; ++n)
        if (there.part[n] != here.part[n])
            return there.part[n] < here.part[n] ? std::string()
                 : std::to_string(there.part[0]) + "." + std::to_string(there.part[1]) + "." + std::to_string(there.part[2]);
    return {};
}
}
