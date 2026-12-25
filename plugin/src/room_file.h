// Wardrobe Studio: the furnished studio room, read from WardrobeStudio_studio.txt beside the plugin. All rights reserved.

#pragma once
#include <charconv>
#include <cstdio>
#include <map>
#include <string>
#include <string_view>
#include <vector>

#include "room_plan.h"

namespace room_file {
using room_plan::Piece;
using room_plan::V;
struct Light { V at; int r = 255, g = 250, b = 242; float range = 9, strength = 4; };
struct Room {
    bool shell = true;
    int brightness = -1;
    bool states = false, sun = true;
    std::vector<Light> lights;
    std::vector<Piece> pieces;
    std::map<uint64_t, std::string> names;
};
constexpr size_t kMostPieces = 400, kMostLights = 5;

inline void angles(float x, float y, float z, float w, Piece& p) {
    const float deg = 57.2957795f;
    const float r00 = 1 - 2 * (y * y + z * z), r01 = 2 * (x * y - z * w), r10 = 2 * (x * y + z * w), r11 = 1 - 2 * (x * x + z * z);
    const float r20 = 2 * (x * z - y * w), r21 = 2 * (y * z + x * w), r22 = 1 - 2 * (x * x + y * y);
    const float flat = std::sqrt(r01 * r01 + r11 * r11);
    p.pitch = std::atan2(r21, flat) * deg;
    if (flat < 0.0005f) p.roll = 0, p.yaw = std::atan2(r10, r00) * deg;
    else p.roll = std::atan2(-r20, r22) * deg, p.yaw = std::atan2(-r01, r11) * deg;
}

inline std::vector<std::string_view> fields(std::string_view line) {
    std::vector<std::string_view> f;
    for (size_t at = 0; at <= line.size();) {
        const size_t end = line.find('\t', at) == std::string_view::npos ? line.size() : line.find('\t', at);
        f.push_back(line.substr(at, end - at));
        at = end + 1;
    }
    return f;
}
template <class T> bool number(std::string_view s, T& v) {
    const auto r = std::from_chars(s.data(), s.data() + s.size(), v);
    return r.ec == std::errc{} && r.ptr == s.data() + s.size();
}
inline bool key(std::string_view s, uint64_t& v) {
    if (s.size() > 2 && s[0] == '0' && (s[1] | 32) == 'x') s.remove_prefix(2);
    const auto r = std::from_chars(s.data(), s.data() + s.size(), v, 16);
    return r.ec == std::errc{} && r.ptr == s.data() + s.size() && v;
}

inline bool parse(std::string_view text, Room& out, std::string& why) {
    Room r;
    int line = 0;
    bool head = false;
    const auto no = [&](const char* what) { why = "line " + std::to_string(line) + ": " + what; return false; };
    for (size_t at = 0; at < text.size();) {
        const size_t end = text.find('\n', at) == std::string_view::npos ? text.size() : text.find('\n', at);
        std::string_view l = text.substr(at, end - at);
        at = end + 1;
        ++line;
        if (!l.empty() && l.back() == '\r') l.remove_suffix(1);
        if (l.empty() || l[0] == '#') continue;
        if (!head) {
            if (l != "WardrobeStudio studio room 1") return no("not a room file of this version");
            head = true;
            continue;
        }
        const auto f = fields(l);
        if (f[0] == "base") {
            if (f.size() != 2 || (f[1] != "shell" && f[1] != "floor")) return no("base is shell or floor");
            r.shell = f[1] == "shell";
        } else if (f[0] == "brightness") {
            if (f.size() != 2 || !number(f[1], r.brightness) || r.brightness < 0 || r.brightness > 20) return no("brightness is 0 to 20");
        } else if (f[0] == "lampstates" || f[0] == "sun") {
            if (f.size() != 2 || (f[1] != "0" && f[1] != "1")) return no("lampstates and sun are 0 or 1");
            (f[0] == "sun" ? r.sun : r.states) = f[1] == "1";
        } else if (f[0] == "light") {
            Light q;
            if (f.size() != 9 || !number(f[1], q.at.x) || !number(f[2], q.at.y) || !number(f[3], q.at.z) || !number(f[4], q.r) || !number(f[5], q.g) || !number(f[6], q.b) ||
                !number(f[7], q.range) || !number(f[8], q.strength))
                return no("a light has 8 numbers");
            if (!(std::fabs(q.at.x) < 8 && std::fabs(q.at.y) < 8 && std::fabs(q.at.z) < 8 && q.range > 0 && q.range < 50 && q.strength >= 0 && q.strength < 1000) || (q.r | q.g | q.b) < 0 ||
                q.r > 255 || q.g > 255 || q.b > 255)
                return no("a light out of bounds");
            if (r.lights.size() == kMostLights) return no("too many lights");
            r.lights.push_back(q);
        } else if (f[0] == "piece") {
            Piece p{room_plan::THING, 0, {}, {}, 0, 0};
            float x, y, z, w;
            int must = 0;
            uint64_t state = 0;
            if ((f.size() != 13 && f.size() != 14) || (f.size() == 14 && (!key(f[13], state) || state > 0xFFFFFFFFull)) || !number(f[1], must) || !key(f[2], p.key) || !number(f[3], p.tint) || !number(f[4], p.at.x) || !number(f[5], p.at.y) || !number(f[6], p.at.z) ||
                !number(f[7], x) || !number(f[8], y) || !number(f[9], z) || !number(f[10], w))
                return no("a piece has 12 or 13 fields");
            if (!(std::fabs(p.at.x) < 8 && std::fabs(p.at.y) < 8 && std::fabs(p.at.z) < 8)) return no("a piece is not in the room");
            const float n = std::sqrt(x * x + y * y + z * z + w * w);
            if (!(std::fabs(n - 1) < 0.01f)) return no("the turn is not a unit quaternion");
            if (p.tint < -1 || p.tint > 127) return no("a tint number is 0 to 127, or -1 for none");
            angles(x / n, y / n, z / n, w / n, p);
            p.must = must != 0;
            p.origin = true;
            p.state = uint32_t(state);
            p.loose = f[11].find('F') != std::string_view::npos;
            if (p.key == room_plan::kDisc) p.group = room_plan::DISC;
            else if (f[11].find('L') != std::string_view::npos || state) p.group = room_plan::LAMP;
            if (r.pieces.size() == kMostPieces) return no("too many pieces");
            r.names[p.key] = std::string(f[12]);
            r.pieces.push_back(p);
        } else {
            return no("unknown word");
        }
    }
    if (!head) return why = "the file is empty", false;
    if (r.pieces.empty()) return why = "no pieces in it", false;
    out = std::move(r);
    return true;
}

inline std::vector<Piece> whole(const Room& f) {
    const Piece* disc = nullptr;
    for (const Piece& p : f.pieces)
        if (p.group == room_plan::DISC) { disc = &p; break; }
    std::vector<Piece> r;
    for (Piece p : room_plan::room(2)) {
        if (p.group == room_plan::LAMP || p.group == room_plan::PANEL) continue;
        if (!f.shell && (p.group == room_plan::PAPER || p.key == room_plan::kGate)) continue;
        if (disc && p.group == room_plan::DISC) continue;
        if (disc && p.group == room_plan::SOLID) p.at = {disc->at.x, disc->at.y, disc->at.z + room_plan::kDiscTop - 0.90f};
        r.push_back(p);
    }
    for (Piece p : f.pieces) {
        if (p.group == room_plan::DISC) p.must = true;
        r.push_back(p);
    }
    return r;
}
}
