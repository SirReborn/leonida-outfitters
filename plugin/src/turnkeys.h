// Wardrobe Studio: which keys turn the character on the wardrobe page: the ones the player walks left and right with. All rights reserved.
#pragma once
#include <cstdint>
#include <cstdlib>
#include <string>

namespace turnkeys {
constexpr int kMost = 4;
struct Keys {
    int left[kMost] = {'A'}, right[kMost] = {'D'};
    bool operator==(const Keys&) const = default;
    bool usual() const { return *this == Keys{}; }
};
inline bool holds(const int (&set)[kMost], int vk) {
    for (const int k : set) if (k && k == vk) return true;
    return false;
}

inline int keyOf(const std::string& name) {
    if (name.size() == 1 && ((name[0] >= 'A' && name[0] <= 'Z') || (name[0] >= '0' && name[0] <= '9'))) return name[0];
    for (const char* pad : {"NUMPAD", "NUM"}) {
        const std::string p = pad;
        if (name.size() == p.size() + 1 && name.rfind(p, 0) == 0 && name.back() >= '0' && name.back() <= '9') return 0x60 + name.back() - '0';
    }
    return 0;
}
inline std::string plain(const std::string& s) {
    std::string r;
    for (const char c : s) if (c != ' ' && c != '\t' && c != '\r' && c != '_' && c != '"') r += c >= 'a' && c <= 'z' ? char(c - 32) : c;
    return r;
}

inline bool read(const std::string& text, Keys* out) {
    Keys k;
    bool left = false, right = false;
    for (size_t at = 0; at < text.size();) {
        size_t end = text.find('\n', at);
        if (end == std::string::npos) end = text.size();
        std::string line = text.substr(at, end - at);
        at = end + 1;
        line = line.substr(0, line.find_first_of("#;"));
        const size_t eq = line.find('=');
        if (eq == std::string::npos) continue;
        const std::string name = plain(line.substr(0, eq)), value = plain(line.substr(eq + 1));
        if (name == "ENABLED" && (value == "0" || value == "FALSE" || value == "OFF")) return false;
        const bool l = name == "MOVELEFT", r = name == "MOVERIGHT";
        if (!l && !r) continue;
        int (&set)[kMost] = l ? k.left : k.right;
        for (int& v : set) v = 0;
        int n = 0;
        for (size_t p = 0; p <= value.size() && n < kMost;) {
            size_t c = value.find(',', p);
            if (c == std::string::npos) c = value.size();
            if (const int vk = keyOf(value.substr(p, c - p)); vk && !holds(set, vk)) set[n++] = vk;
            p = c + 1;
        }
        (l ? left : right) = n > 0;
    }
    if (!left || !right) return false;
    for (const int v : k.left) if (v && holds(k.right, v)) return false;
    *out = k;
    return true;
}

inline bool phoneOnly(const std::string& options) {
    bool on = false;
    for (size_t at = 0; at < options.size();) {
        size_t end = options.find('\n', at);
        if (end == std::string::npos) end = options.size();
        std::string line = options.substr(at, end - at);
        at = end + 1;
        line = line.substr(0, line.find_first_of("#;"));
        const size_t eq = line.find('=');
        if (eq == std::string::npos || plain(line.substr(0, eq)) != "PHONEONLY") continue;
        const std::string v = plain(line.substr(eq + 1));
        on = v == "1" || v == "ON" || v == "TRUE" || v == "YES";
    }
    return on;
}

inline void byPlace(Keys* k, int left, int right) {
    const auto letter = [](int v) { return v >= 'A' && v <= 'Z'; };
    if (!k->usual() || !letter(left) || !letter(right) || left == right) return;
    k->left[0] = left, k->right[0] = right;
}
inline std::string text(const int (&set)[kMost]) {
    std::string r;
    for (const int k : set) {
        if (!k) continue;
        if (!r.empty()) r += ", ";
        if (k >= 0x60 && k <= 0x69) r += "Num", r += char('0' + k - 0x60);
        else r += char(k);
    }
    return r;
}
}
