#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <string>
#include <vector>

#include "toastboard.h"

namespace toaststyle {

constexpr uint32_t kFillLeft = 0x111113F5, kFillRight = 0x27262FF5;
constexpr uint32_t kEdge = 0x20202CFF;
constexpr uint32_t kText = 0xEDEDEFFF;

constexpr const char* kFont = "Figtree";
constexpr const char* kFontFile = "fonts/Figtree.ttf";
constexpr float kDrop = 0.61f, kDropSegoe = 0.74f;
constexpr float TS = 0.0195f;
constexpr int LEAD_WEIGHT = 700, BODY_WEIGHT = 400;
constexpr float W_MAX = 0.32f, W_MIN = 0.06f;
constexpr float H = 0.046f, GAP = 0.008f, PAD = 0.009f;
constexpr float RADIUS = 0.f;
constexpr float TOP = 0.265f, LEFT = 0.017f;
constexpr float SLIDE = 0.012f;

constexpr uint32_t kKeyFill = 0xF2F2F2FF, kKeyText = 0x121212FF;
constexpr float KEY_H = 0.0257f, KEY_TS = 0.0150f, KEY_TS_MIN = 0.0085f;
constexpr float KEY_PAD = 0.0018f;
constexpr float KEY_RADIUS = 0.0030f;
constexpr int KEY_WEIGHT = 700;

constexpr int ZONE_PLACES = 6;
inline float left() {
    static float cur = LEFT;
    static ULONGLONG last = 0;
    float want = toastboard::clearLeft(LEFT, TOP, W_MAX, float(ZONE_PLACES) * (H + GAP), LEFT);
    if (want + W_MAX > 1.f - LEFT) want = LEFT;
    const ULONGLONG now = GetTickCount64();
    const ULONGLONG dt = now - last;
    if (last == 0 || dt > 500) cur = want;
    else cur += (want - cur) * std::min(1.f, float(dt) * 0.014f);
    if (std::fabs(want - cur) < 0.0004f) cur = want;
    last = now;
    return cur;
}

inline const char* font() {
    static const bool ok = loadFont(kFontFile) != FALSE;
    return ok ? kFont : nullptr;
}

inline std::string keyLabel(const std::string& k) {
    if (k == "PageDown") return "PgDn";
    if (k == "PageUp") return "PgUp";
    return k;
}

inline int (*logoTexture)(const char* key, float wantPx, int* gotPx) = nullptr;
constexpr float LOGO = 1.15f;
constexpr float LOGO_GAP = 0.24f;
struct ModName { const char* name; const char* key; };
constexpr ModName kModNames[] = {{"Wardrobe Studio", "wardrobestudio"}, {"Leonida Outfitters", "leonidaoutfitters"}};
constexpr char kLogoMark = '\x01';

inline std::string withLogo(const std::string& msg) {
    if (!logoTexture || msg.find(kLogoMark) != std::string::npos) return msg;
    auto word = [](char c) { return (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9'); };
    size_t best = std::string::npos, bestEnd = 0;
    int which = -1;
    for (int i = 0; i < int(sizeof(kModNames) / sizeof(kModNames[0])); ++i) {
        const std::string n = kModNames[i].name;
        for (size_t at = msg.find(n); at != std::string::npos; at = msg.find(n, at + 1)) {
            const size_t end = at + n.size();
            const char after = end < msg.size() ? msg[end] : ' ';
            const bool whole = (at == 0 || !word(msg[at - 1])) && !word(after) && after != '\'' && after != '\\' &&
                               after != '/';
            if (!whole) continue;
            if (at < best) best = at, bestEnd = end, which = i;
            break;
        }
    }
    if (which < 0) return msg;
    return msg.substr(0, bestEnd) + kLogoMark + char('0' + which) + msg.substr(bestEnd);
}

struct Piece {
    std::string text; bool key; float w; float ts;
    int weight = 400;
    int tex = -1, px = 0; float gapL = 0.f, gapR = 0.f;
};

inline bool logoPiece(int which, char next, float pxW, float pxH, Piece* out) {
    if (!logoTexture || which < 0 || which >= int(sizeof(kModNames) / sizeof(kModNames[0])) || pxW <= 0.f) return false;
    int got = 0;
    const int tex = logoTexture(kModNames[which].key, TS * LOGO * pxH, &got);
    if (tex < 0 || got <= 0) return false;
    Piece p{std::string(), false, 0.f, TS};
    p.tex = tex, p.px = got;
    p.gapL = std::round(TS * LOGO_GAP * pxH);
    p.gapR = (next == ':' || next == ',' || next == '.' || next == ';') ? std::round(TS * LOGO_GAP * 0.5f * pxH) : 0.f;
    p.w = (p.gapL + float(got) + p.gapR) / pxW;
    *out = p;
    return true;
}

inline std::vector<Piece> pieces(const std::string& body, float aspect, int weight = BODY_WEIGHT, bool keys = true) {
    int pxW = 0, pxH = 0;
    getOverlaySize(&pxW, &pxH);
    std::vector<Piece> out;
    auto addText = [&](const std::string& t) {
        size_t i = 0;
        while (i < t.size()) {
            const size_t m = t.find(kLogoMark, i);
            if (m == std::string::npos) { out.push_back({t.substr(i), false, 0.f, TS, weight}); break; }
            if (m > i) out.push_back({t.substr(i, m - i), false, 0.f, TS, weight});
            const int which = m + 1 < t.size() ? t[m + 1] - '0' : -1;
            const char next = m + 2 < t.size() ? t[m + 2] : ' ';
            Piece p{};
            if (logoPiece(which, next, float(pxW), float(pxH), &p)) out.push_back(p);
            i = m + 2;
        }
    };
    size_t i = 0;
    while (i < body.size()) {
        const size_t o = keys ? body.find('[', i) : std::string::npos;
        const size_t c = o == std::string::npos ? std::string::npos : body.find(']', o);
        if (c == std::string::npos || c - o < 2 || c - o > 13) { addText(body.substr(i)); break; }
        if (o > i) addText(body.substr(i, o - i));
        out.push_back({keyLabel(body.substr(o + 1, c - o - 1)), true, 0.f, KEY_TS});
        i = c + 1;
    }
    for (auto& p : out) {
        if (p.tex >= 0) continue;
        if (!p.key) {
            p.w = measureText(p.text.c_str(), TS, font(), p.weight, 5);
            continue;
        }
        const float square = KEY_H * aspect, room = square - 2 * KEY_PAD;
        const float lw = measureText(p.text.c_str(), KEY_TS, font(), KEY_WEIGHT, 5);
        p.ts = lw > room ? std::max(KEY_TS_MIN, KEY_TS * room / lw) : KEY_TS;
        p.w = std::max(square, lw * p.ts / KEY_TS + 2 * KEY_PAD);
    }
    return out;
}

inline bool hasMarks(const std::string& msg) { return msg.find("**") != std::string::npos || msg.find("[[") != std::string::npos; }
inline std::string plainText(const std::string& msg) {
    std::string s;
    for (size_t i = 0; i < msg.size();) {
        if (msg.compare(i, 2, "**") == 0) { i += 2; continue; }
        if (msg.compare(i, 2, "[[") == 0) {
            const size_t e = msg.find("]]", i);
            if (e != std::string::npos) { i = e + 2; if (i < msg.size() && msg[i] == ' ') ++i; continue; }
        }
        s += msg[i] == '\n' ? ' ' : msg[i];
        ++i;
    }
    return s;
}
inline std::vector<Piece> markedPieces(const std::string& msg) {
    int pxW = 0, pxH = 0;
    getOverlaySize(&pxW, &pxH);
    std::vector<Piece> out;
    std::string t;
    int weight = BODY_WEIGHT;
    auto flush = [&] {
        if (!t.empty()) out.push_back({t, false, measureText(t.c_str(), TS, font(), weight, 5), TS, weight});
        t.clear();
    };
    for (size_t i = 0; i < msg.size();) {
        if (msg.compare(i, 2, "**") == 0) { flush(); weight = weight == BODY_WEIGHT ? LEAD_WEIGHT : BODY_WEIGHT; i += 2; continue; }
        const size_t e = msg.compare(i, 2, "[[") == 0 ? msg.find("]]", i) : std::string::npos;
        if (e != std::string::npos) {
            flush();
            const std::string key = msg.substr(i + 2, e - i - 2);
            i = e + 2;
            int got = 0;
            const int tex = logoTexture && pxW > 0 ? logoTexture(key.c_str(), TS * LOGO * pxH, &got) : -1;
            if (tex >= 0 && got > 0) {
                Piece p{std::string(), false, float(got) / float(pxW), TS};
                p.tex = tex, p.px = got;
                out.push_back(p);
            } else if (i < msg.size() && msg[i] == ' ') ++i;
            else if (!out.empty() && out.back().text == " ") out.pop_back();
            continue;
        }
        if (msg[i] == '\n') { flush(); out.push_back({"\n", false, 0.f, TS}); ++i; continue; }
        t += msg[i++];
    }
    flush();
    return out;
}

inline std::string plainOf(const std::vector<Piece>& ps) {
    std::string s;
    for (const auto& p : ps) s += p.text;
    return s;
}

inline void drawPiece(const Piece& p, float cx, float mid, float ty, float drop, float fade, int pxW, int pxH) {
    auto a = [&](uint32_t rgba) { return (rgba & 0xFFFFFF00u) | uint32_t(float(rgba & 0xFF) * fade); };
    const char* f = font();
    if (p.tex >= 0) {
        if (pxW <= 0 || pxH <= 0) return;
        const float x = std::round(cx * float(pxW) + p.gapL), y = std::round(mid * float(pxH) - float(p.px) * 0.5f);
        drawImageEx(p.tex, x / float(pxW), y / float(pxH), float(p.px) / float(pxW), float(p.px) / float(pxH), fade, 0.f);
    } else if (p.key) {
        drawRoundRect(cx, mid - KEY_H * 0.5f, p.w, KEY_H, KEY_RADIUS, a(kKeyFill));
        drawTextEx(p.text.c_str(), cx + p.w * 0.5f, mid - p.ts * drop, p.ts, a(kKeyText), 1, f, KEY_WEIGHT, 5, 0.f);
    } else {
        drawTextEx(p.text.c_str(), cx, ty, TS, a(kText), 0, f, p.weight, 5, 0.f);
    }
}

inline void draw(const std::string& text, int place, float ease, float fade) {
    auto a = [&](uint32_t rgba) { return (rgba & 0xFFFFFF00u) | uint32_t(float(rgba & 0xFF) * fade); };
    int pxW = 0, pxH = 0;
    getOverlaySize(&pxW, &pxH);
    const float aspect = pxW > 0 && pxH > 0 ? float(pxH) / float(pxW) : 9.f / 16.f;
    const char* f = font();
    const float drop = f ? kDrop : kDropSegoe;
    const std::string msg = withLogo(text);

    std::string lead, body = msg;
    if (const size_t p = msg.find(": "); p != std::string::npos && p <= 32) {
        lead = msg.substr(0, p + 1);
        body = msg.substr(p + 1);
    }
    const auto lps = pieces(lead, aspect, LEAD_WEIGHT, false);
    float leadW = 0.f;
    for (const auto& p : lps) leadW += p.w;
    const auto ps = pieces(body, aspect);
    float bodyW = 0.f;
    for (const auto& p : ps) bodyW += p.w;
    const float need = leadW + bodyW + 2 * PAD;
    const bool tooLong = need > W_MAX;
    const float w = std::clamp(need, W_MIN, W_MAX);
    const float x = left() - (1.f - ease) * SLIDE, y = TOP + float(place) * (H + GAP);
    const float mid = y + H * 0.5f, ty = mid - TS * drop;

    drawGradient(x, y, w, H, RADIUS, a(kFillLeft), a(kFillRight), 0.f);
    drawRoundRectOutline(x, y, w, H, RADIUS, pxH > 0 ? 1.f / float(pxH) : 0.001f, a(kEdge));
    float cx = x + PAD;
    if (!lead.empty()) {
        if (tooLong) {
            drawTextEx(plainOf(lps).c_str(), cx, ty, TS, a(kText), 0, f, LEAD_WEIGHT, 5, w - 2 * PAD);
        } else {
            for (const auto& p : lps) { drawPiece(p, cx, mid, ty, drop, fade, pxW, pxH); cx += p.w; }
        }
        if (tooLong) cx += measureText(plainOf(lps).c_str(), TS, f, LEAD_WEIGHT, 5);
    }
    if (tooLong) {
        const float room = x + w - PAD - cx;
        if (room > 0.f) drawTextEx(plainOf(ps).c_str(), cx, ty, TS, a(kText), 0, f, BODY_WEIGHT, 5, room);
        return;
    }
    for (const auto& p : ps) {
        drawPiece(p, cx, mid, ty, drop, fade, pxW, pxH);
        cx += p.w;
    }
}

constexpr int MAX_LINES = 4;
constexpr float LH = TS * 1.32f;
constexpr float VPAD = (H - LH) * 0.5f;

struct Line { std::vector<Piece> parts; float w = 0.f; bool cut = false; };

inline std::vector<Line> wrapLines(const std::vector<Piece>& parts, float firstIndent, float inner) {
    std::vector<Piece> toks;
    for (const Piece& p : parts) {
        if (p.key || p.tex >= 0 || p.text == "\n") { toks.push_back(p); continue; }
        size_t i = 0;
        while (i < p.text.size()) {
            size_t sp = p.text.find(' ', i);
            const size_t end = sp == std::string::npos ? p.text.size() : sp + 1;
            Piece w{p.text.substr(i, end - i), false, 0.f, TS, p.weight};
            w.w = measureText(w.text.c_str(), TS, font(), p.weight, 5);
            toks.push_back(w);
            i = end;
        }
    }
    std::vector<Line> lines(1);
    float x = firstIndent;
    for (size_t k = 0; k < toks.size(); ++k) {
        const Piece& t = toks[k];
        if (t.text == "\n") {
            if (int(lines.size()) < MAX_LINES) lines.emplace_back(), x = 0.f;
            continue;
        }

        if (x + t.w > inner && !lines.back().parts.empty() && t.tex < 0) {
            if (int(lines.size()) == MAX_LINES) {
                Line& last = lines.back();
                for (size_t r = k; r < toks.size(); ++r) last.parts.push_back(toks[r]);
                last.cut = true;
                last.w = inner - (lines.size() == 1 ? firstIndent : 0.f);
                return lines;
            }
            lines.emplace_back();
            x = 0.f;
        }
        lines.back().parts.push_back(t);
        lines.back().w += t.w;
        x += t.w;
    }
    for (Line& l : lines) {
        const float room = inner - (&l == &lines.front() ? firstIndent : 0.f);
        if (l.w > room) { l.cut = true; l.w = room; }
    }
    return lines;
}

struct Layout { std::string lead; std::vector<Piece> leadParts; float leadW = 0.f, w = 0.f, h = H; std::vector<Line> lines; };
inline Layout layout(const std::string& text) {
    int pxW = 0, pxH = 0;
    getOverlaySize(&pxW, &pxH);
    const float aspect = pxW > 0 && pxH > 0 ? float(pxH) / float(pxW) : 9.f / 16.f;
    const bool marks = hasMarks(text);
    const std::string msg = marks ? text : withLogo(text);
    Layout L;
    std::string body = msg;
    if (const size_t p = marks ? std::string::npos : msg.find(": "); p != std::string::npos && p <= 32) {
        L.lead = msg.substr(0, p + 1);
        body = msg.substr(p + 1);
    }
    L.leadParts = pieces(L.lead, aspect, LEAD_WEIGHT, false);
    for (const auto& p : L.leadParts) L.leadW += p.w;
    const float inner = W_MAX - 2 * PAD;
    L.lines = wrapLines(marks ? markedPieces(text) : pieces(body, aspect), L.leadW, inner);
    float widest = 0.f;
    for (size_t i = 0; i < L.lines.size(); ++i) widest = std::max(widest, L.lines[i].w + (i == 0 ? L.leadW : 0.f));
    L.w = std::clamp(widest + 2 * PAD, W_MIN, W_MAX);
    L.h = std::max(H, float(L.lines.size()) * LH + 2 * VPAD);
    return L;
}

inline int slotsFor(const std::string& msg) {
    const Layout L = layout(msg);
    return std::max(1, int(std::ceil((L.h + GAP) / (H + GAP) - 0.001f)));
}

inline void drawWrapped(const std::string& msg, int place, float ease, float fade) {
    auto a = [&](uint32_t rgba) { return (rgba & 0xFFFFFF00u) | uint32_t(float(rgba & 0xFF) * fade); };
    int pxW = 0, pxH = 0;
    getOverlaySize(&pxW, &pxH);
    const char* f = font();
    const float drop = f ? kDrop : kDropSegoe;
    const Layout L = layout(msg);
    const float x = left() - (1.f - ease) * SLIDE, y = TOP + float(place) * (H + GAP);
    drawGradient(x, y, L.w, L.h, RADIUS, a(kFillLeft), a(kFillRight), 0.f);
    drawRoundRectOutline(x, y, L.w, L.h, RADIUS, pxH > 0 ? 1.f / float(pxH) : 0.001f, a(kEdge));
    for (size_t i = 0; i < L.lines.size(); ++i) {
        const Line& ln = L.lines[i];
        const float mid = y + VPAD + LH * (float(i) + 0.5f), ty = mid - TS * drop;
        float cx = x + PAD;
        if (i == 0 && !L.lead.empty()) {
            for (const auto& p : L.leadParts) { drawPiece(p, cx, mid, ty, drop, fade, pxW, pxH); cx += p.w; }
        }
        if (ln.cut) {
            const float room = x + L.w - PAD - cx;
            if (room > 0.f) drawTextEx(plainOf(ln.parts).c_str(), cx, ty, TS, a(kText), 0, f, BODY_WEIGHT, 5, room);
            continue;
        }
        for (const auto& p : ln.parts) {
            drawPiece(p, cx, mid, ty, drop, fade, pxW, pxH);
            cx += p.w;
        }
    }
}

}
