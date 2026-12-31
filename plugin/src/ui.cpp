// Wardrobe Studio: what the plugin draws itself: the screen fade, toasts (ws::notify) and the progress strip.
// The only file that draws. Colours, sizes and times come from theme.h and toaststyle.h. All rights reserved.
#include "ui.h"

#include "blackframe.h"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <deque>
#include <mutex>
#include <utility>
#include <vector>

#include "modlogo.h"
#include "nativeshop.h"
#include "theme.h"
#include "toastboard.h"
#include "toaststyle.h"

namespace ui {
namespace {
using namespace theme;

int logoTexture(const char* key, float wantPx, int* gotPx) {
    const int px = modlogo::pick(wantPx);
    if (gotPx) *gotPx = px;
    static std::mutex lock;
    static std::vector<std::pair<std::wstring, int>> cache;
    const std::wstring file = modlogo::file(ws::moduleDir() + L"WardrobeStudio\\", key, px);
    std::lock_guard<std::mutex> g(lock);
    for (const auto& c : cache)
        if (c.first == file) return c.second;
    char utf8[MAX_PATH * 3] = {};
    WideCharToMultiByte(CP_UTF8, 0, file.c_str(), -1, utf8, int(sizeof utf8), nullptr, nullptr);
    const int tex = GetFileAttributesW(file.c_str()) != INVALID_FILE_ATTRIBUTES ? createTexture(utf8) : -1;
    cache.emplace_back(file, tex);
    return tex;
}

struct Toast {
    std::string text;
    uint64_t until;
    LONG64 key;
    uint64_t born;
    int slots = 1;
};
inline LONG64 slotKey(LONG64 key, int j) { return key | (LONG64(j) << 48); }
std::mutex g_toastLock;

std::deque<Toast> g_toasts;
LONG64 g_toastKey = 0;

struct Progress {
    std::string text, widest;
    float done = 0.f;
    uint64_t born = 0, last = 0, endAt = 0;
    bool onBoard = false;
};
Progress g_progress;
constexpr LONG64 kProgressKey = LONG64(0x50524F47) << 20;

void drawProgress(const Progress& p, int place, float ease, float fade) {
    namespace T = toaststyle;
    auto a = [&](uint32_t rgba) { return (rgba & 0xFFFFFF00u) | uint32_t(float(rgba & 0xFF) * fade); };
    int pxW = 0, pxH = 0;
    getOverlaySize(&pxW, &pxH);
    if (pxW <= 0 || pxH <= 0) return;
    const char* f = T::font();
    const float drop = f ? T::kDrop : T::kDropSegoe;
    const T::Layout L = T::layout(p.text);
    const float w = std::max(T::layout(p.widest).w, L.w);
    const float x = T::left() - (1.f - ease) * T::SLIDE, y = T::TOP + float(place) * (T::H + T::GAP);
    const float mid = y + T::H * 0.5f, ty = mid - T::TS * drop;
    drawGradient(x, y, w, T::H, T::RADIUS, a(T::kFillLeft), a(T::kFillRight), 0.f);
    drawRoundRectOutline(x, y, w, T::H, T::RADIUS, 1.f / float(pxH), a(T::kEdge));
    float cx = x + T::PAD;
    for (const auto& q : L.leadParts) { T::drawPiece(q, cx, mid, ty, drop, fade, pxW, pxH); cx += q.w; }
    if (!L.lines.empty())
        for (const auto& q : L.lines[0].parts) { T::drawPiece(q, cx, mid, ty, drop, fade, pxW, pxH); cx += q.w; }

    const float barH = std::max(2.f, std::round(PROGRESS_H * float(pxH)));
    const float bottom = std::round((y + T::H - PROGRESS_FOOT) * float(pxH));
    const float left = std::round((x + T::PAD) * float(pxW)), right = std::round((x + w - T::PAD) * float(pxW));
    const float fillW = std::round((right - left) * std::clamp(p.done, 0.f, 1.f));
    const float by = (bottom - barH) / float(pxH), bh = barH / float(pxH);
    drawRect(left / float(pxW), by, (right - left) / float(pxW), bh, a(kProgressTrack));
    if (fillW > 0.f) drawRect(left / float(pxW), by, fillW / float(pxW), bh, a(kProgressFill));
}

void drawToasts() {
    std::lock_guard<std::mutex> lock(g_toastLock);
    toaststyle::logoTexture = &logoTexture;
    const uint64_t t = ws::now();
    while (!g_toasts.empty() && t >= g_toasts.front().until) g_toasts.pop_front();
    Progress& pg = g_progress;
    const bool pgLive = pg.born && (pg.endAt ? t < pg.endAt : t - pg.last < PROGRESS_KEEP_MS);
    if (pgLive) {
        bool there = false;
        for (const auto& q : toastboard::places(toastboard::WardrobeStudio)) there |= q.first == kProgressKey;
        if (there) toastboard::refresh(toastboard::WardrobeStudio, kProgressKey, LONG64(PROGRESS_KEEP_MS));
        else toastboard::add(toastboard::WardrobeStudio, kProgressKey, LONG64(PROGRESS_KEEP_MS));
        pg.onBoard = true;
    } else if (pg.born) {
        if (pg.onBoard) toastboard::drop(toastboard::WardrobeStudio, kProgressKey);
        pg = Progress{};
    }
    if (g_toasts.empty() && !pgLive) return;
    const bool shared = toastboard::board() != nullptr;
    const auto places = toastboard::places(toastboard::WardrobeStudio);
    int local = 0;
    for (auto it = g_toasts.rbegin(); it != g_toasts.rend(); local += it->slots, ++it) {
        int place = shared ? -1 : local;
        for (const auto& p : places)
            for (int j = 0; j < it->slots; ++j)
                if (p.first == slotKey(it->key, j) && (place < 0 || !shared || p.second < place)) place = p.second;
        if (place < 0) continue;
        const uint64_t left = it->until - t, age = t - it->born;
        const float in = age < TOAST_IN_MS ? float(age) / float(TOAST_IN_MS) : 1.f;
        const float ease = 1.f - (1.f - in) * (1.f - in);
        const float fade = std::min(ease, left < TOAST_FADE_MS ? float(left) / float(TOAST_FADE_MS) : 1.f);
        toaststyle::drawWrapped(it->text, place, ease, fade);
    }
    if (pgLive) {
        int place = shared ? -1 : local;
        for (const auto& p : places)
            if (p.first == kProgressKey) { place = p.second; break; }
        if (place < 0) return;
        const uint64_t age = t - pg.born;
        const float in = age < TOAST_IN_MS ? float(age) / float(TOAST_IN_MS) : 1.f;
        const float ease = 1.f - (1.f - in) * (1.f - in);
        const uint64_t end = pg.endAt ? pg.endAt : pg.last + PROGRESS_KEEP_MS;
        const uint64_t left = end > t ? end - t : 0;
        drawProgress(pg, place, ease, std::min(ease, left < TOAST_FADE_MS ? float(left) / float(TOAST_FADE_MS) : 1.f));
    }
}
}

float g_fade = 0.f, g_fadeTarget = 0.f;
uint64_t g_fadeLast = 0, g_fadeOutMs = FADE_OUT_MS;
BlackFrame g_frame;
void drawFade() {
    g_frame.drawn = true;
    const uint64_t t = ws::now();
    const float step = float(t - g_fadeLast);
    g_fadeLast = t;
    if (g_fade < g_fadeTarget) g_fade = std::min(g_fadeTarget, g_fade + step / float(g_fadeOutMs));
    else if (g_fade > g_fadeTarget) g_fade = std::max(g_fadeTarget, g_fade - step / float(FADE_IN_MS));
    if (g_fade <= 0.f) return;
    drawRect(0.f, 0.f, 1.f, 1.f, (kFadeColour << 8) | uint32_t(g_fade * 255.f + 0.5f));
}
void fade(bool black, uint64_t ms) {
    g_fadeOutMs = ms ? ms : FADE_OUT_MS;
    if (g_fade == g_fadeTarget) g_fadeLast = ws::now();
    g_fadeTarget = black ? 1.f : 0.f;
}
void blackNow() {
    g_fade = g_fadeTarget = 1.f;
    g_fadeLast = ws::now();
}
bool faded() { return g_fade >= 1.f; }
void* g_mainFiber = nullptr;
void waitFrame() {
    if (GetCurrentFiber() != g_mainFiber) return WAIT(0);
    g_frame.handOver([] { drawFade(); }, [] { WAIT(0); });
}

int iconTexture(const char* name) {
    static std::vector<std::pair<std::string, int>> cache;
    for (const auto& c : cache)
        if (c.first == name) return c.second;
    const std::wstring file = ws::moduleDir() + L"WardrobeStudio\\icons\\" + std::wstring(name, name + strlen(name)) + L".png";
    char utf8[MAX_PATH * 3] = {};
    WideCharToMultiByte(CP_UTF8, 0, file.c_str(), -1, utf8, int(sizeof utf8), nullptr, nullptr);
    const int tex = GetFileAttributesW(file.c_str()) != INVALID_FILE_ATTRIBUTES ? createTexture(utf8) : -1;
    if (tex < 0) ws::log("choice box: no icon %s.png (run Install.bat again to make it)", name);
    cache.emplace_back(name, tex);
    return tex;
}

float drawPrompt(float px, float my, float s, float W, float H, const char* words, const char* key, int shape, float in) {
    auto a = [&](uint32_t c) { return (c & 0xFFFFFF00u) | uint32_t(float(c & 0xFF) * in + 0.5f); };
    auto r = [](float v) { return std::round(v); };
    const char* cond = "Bahnschrift";
    const float condDrop = 0.60f, kh = r(PROMPT_KEY_H * s);
    const float ks = PROMPT_KEY_PX * s;
    const float kw = shape ? kh : std::max(kh, r(measureText(key, ks / H, cond, 700, 3) * W + 12.f * s));
    px -= kw;
    const float cx = px + kw / 2.f;
    if (shape == 0) drawRoundRect(px / W, (my - kh / 2.f) / H, kw / W, kh / H, 4.f * s / H, a(kPromptText));
    else drawCircle(cx / W, my / H, kh / 2.f / H, 0.f, a(shape == 1 ? kPromptText : kPromptDark));
    if (shape <= 1) drawTextEx(key, cx / W, (my - ks * condDrop) / H, ks / H, a(kPromptDark), 1, cond, 700, 3, 0.f);
    const float d = 5.f * s;
    if (shape == 2) {
        drawLine((cx - d) / W, (my - d) / H, (cx + d) / W, (my + d) / H, 2.f * s / H, a(kPromptText));
        drawLine((cx - d) / W, (my + d) / H, (cx + d) / W, (my - d) / H, 2.f * s / H, a(kPromptText));
    }
    if (shape == 3) drawCircle(cx / W, my / H, 6.f * s / H, 2.f * s / H, a(kPromptText));
    px -= r(12.f * s);
    const float ps = PROMPT_PX * s;
    px -= r(measureText(words, ps / H, cond, 700, 3) * W);
    const float e = std::max(1.f, r(1.3f * s));
    for (const auto& o : {std::pair{-e, 0.f}, {e, 0.f}, {0.f, -e}, {0.f, e}})
        drawTextEx(words, (px + o.first) / W, (my - ps * condDrop + o.second) / H, ps / H, a(kPromptDark & 0xFFFFFF90u), 0, cond, 700, 3, 0.f);
    drawTextEx(words, px / W, (my - ps * condDrop) / H, ps / H, a(kPromptText), 0, cond, 700, 3, 0.f);
    px -= r(22.f * s);
    return px;
}

float promptRight(float s, float W, float H) { return std::round(W / 2.f + std::min(W, H * 16.f / 9.f) / 2.f - PROMPT_RIGHT * s); }
float promptMiddle(float s, float H) { return std::round(H - (1080.f - PROMPT_Y) * s); }

bool choiceBox(const char* title, const std::vector<ChoiceRow>& rows, int sel, uint64_t ageMs, int pad) {
    int pxW = 0, pxH = 0;
    getOverlaySize(&pxW, &pxH);
    if (pxW <= 0 || pxH <= 0 || rows.empty()) return false;
    const float W = float(pxW), H = float(pxH);
    const float s = std::min(H / 1080.f, W / (BOX_W + 4.f * BOX_PAD));
    const float in = ageMs < BOX_IN_MS ? float(ageMs) / float(BOX_IN_MS) : 1.f;
    auto a = [&](uint32_t c) { return (c & 0xFFFFFF00u) | uint32_t(float(c & 0xFF) * in + 0.5f); };
    auto r = [](float v) { return std::round(v); };
    auto rect = [&](float x, float y, float w, float h, uint32_t c) { drawRect(x / W, y / H, w / W, h / H, a(c)); };
    auto fadeRight = [&](float x, float y, float w, float h, uint32_t from, uint32_t to) {
        drawGradient(x / W, y / H, w / W, h / H, 0.f, a(from), a(to), 0.f);
    };
    auto edge = [&](float x, float y, float w, float h, uint32_t c) {
        const float p = std::max(1.f, r(s));
        rect(x, y, w, p, c), rect(x, y + h - p, w, p, c);
        rect(x, y + p, p, h - 2 * p, c), rect(x + w - p, y + p, p, h - 2 * p, c);
    };
    const char* font = toaststyle::font();
    const float drop = font ? toaststyle::kDrop : toaststyle::kDropSegoe;
    auto text = [&](const char* t, float x, float mid, float px, uint32_t c, int weight) {
        drawTextEx(t, x / W, (mid - px * drop) / H, px / H, a(c), 0, font, weight, 5, 0.f);
    };

    rect(0.f, 0.f, W, H, kBoxDim);
    const float w = r(BOX_W * s), head = r(BOX_HEAD * s), gap = r(BOX_PAD * s), pitch = r(BOX_PITCH * s), rowH = r(BOX_ROW * s);
    const float h = head + gap + float(rows.size() - 1) * pitch + rowH + gap;
    const float x = r((W - w) / 2.f), y = r((H - h) / 2.f), ix = x + gap, iw = w - 2 * gap;
    rect(x, y, w, h, kBoxFill);
    edge(x, y, w, h, kBoxEdge);
    text(title, ix + 18.f * s, y + 39.f * s, BOX_TITLE_PX * s, kBoxTitle, 700);
    const float ly = y + head - r(2.f * s), lh = std::max(1.f, r(2.f * s)), solid = r(iw * BOX_SOLID);
    rect(ix, ly, solid, lh, kBoxPink);
    fadeRight(ix + solid, ly, iw - solid, lh, kBoxPink, kBoxPink & 0xFFFFFF00u);

    for (size_t i = 0; i < rows.size(); i++) {
        const ChoiceRow& row = rows[i];
        const bool on = int(i) == sel;
        const float ry = y + head + gap + float(i) * pitch;
        if (on) {
            const float full = r(iw * BOX_ON_SOLID);
            rect(ix, ry, full, rowH, kBoxOn);
            fadeRight(ix + full, ry, iw - full, rowH, kBoxOn, kBoxOnEnd);
            edge(ix, ry, iw, rowH, kBoxOnEnd);
        }
        const int tex = iconTexture(row.icon);
        if (tex >= 0) {
            const float q = r(row.iconPx * s), qx = r(ix + 40.f * s - q / 2.f), qy = r(ry + rowH / 2.f - q / 2.f);
            pushClip(qx / W, qy / H, q / W, q / H, 0.f);
            drawImage(tex, (qx - (on ? q : 0.f)) / W, qy / H, 2.f * q / W, q / H, in);
            popClip();
        }
        text(row.name, ix + 80.f * s, ry + 27.f * s, BOX_NAME_PX * s, on ? kBoxNameOn : kBoxName, 400);
        text(row.line, ix + 80.f * s, ry + 54.f * s, BOX_LINE_PX * s, on ? kBoxLineOn : kBoxLine, 400);
    }

    const float my = promptMiddle(s, H);
    const float next = drawPrompt(promptRight(s, W, H), my, s, W, H, "BACK", pad ? "B" : "Ctrl", pad == 0 ? 0 : pad == 2 ? 3 : 1, in);
    drawPrompt(next, my, s, W, H, "SELECT", pad ? "A" : "Space", pad == 0 ? 0 : pad == 2 ? 2 : 1, in);
    return true;
}

void pagePrompt(const char* words, const char* key) {
    int pxW = 0, pxH = 0;
    getOverlaySize(&pxW, &pxH);
    if (pxW <= 0 || pxH <= 0 || g_fade > 0.f || g_fadeTarget > 0.f) return;
    const float W = float(pxW), H = float(pxH), s = H / 1080.f;
    drawPrompt(promptRight(s, W, H), promptMiddle(s, H) - std::round(PROMPT_ABOVE * s), s, W, H, words, key, 0, 1.f);
}

void toast(const std::string& msg) { toastFor(msg, TOAST_MS); }
void toastFor(const std::string& msg, uint64_t ms) {
    if (msg.empty()) return;
    toaststyle::logoTexture = &logoTexture;
    std::lock_guard<std::mutex> lock(g_toastLock);
    static const bool boardCleared = (toastboard::clearOwner(toastboard::WardrobeStudio), true);
    (void)boardCleared;
    if (!g_toasts.empty() && g_toasts.back().text == msg) {
        g_toasts.back().until = ws::now() + ms;
        for (int j = 0; j < g_toasts.back().slots; ++j) toastboard::refresh(toastboard::WardrobeStudio, slotKey(g_toasts.back().key, j), LONG64(ms));
        return;
    }
    while (int(g_toasts.size()) >= TOAST_MAX) {
        for (int j = 0; j < g_toasts.front().slots; ++j) toastboard::drop(toastboard::WardrobeStudio, slotKey(g_toasts.front().key, j));
        g_toasts.pop_front();
    }
    const int slots = std::clamp(toaststyle::slotsFor(msg), 1, 4);
    g_toasts.push_back({msg, ws::now() + ms, ++g_toastKey, ws::now(), slots});
    for (int j = 0; j < slots; ++j) toastboard::add(toastboard::WardrobeStudio, slotKey(g_toastKey, j), LONG64(ms));
}

void progress(const std::string& text, float done, const std::string& widest) {
    std::lock_guard<std::mutex> lock(g_toastLock);
    const uint64_t t = ws::now();
    if (!g_progress.born || g_progress.endAt) g_progress = Progress{}, g_progress.born = t;
    g_progress.text = text;
    g_progress.widest = widest;
    g_progress.done = done;
    g_progress.last = t;
}
void progressEnd() {
    std::lock_guard<std::mutex> lock(g_toastLock);
    if (g_progress.born && !g_progress.endAt) g_progress.done = 1.f, g_progress.endAt = ws::now() + TOAST_FADE_MS;
}

void onKey(DWORD key, WORD, BYTE, BOOL, BOOL, BOOL, BOOL isUpNow) {
    perf::onKey(key, !isUpNow);
    perf::Scope perfScope(perf::kKeys);
    nativeshop::onTurnKey(key, !isUpNow);
}

void tick() {
    g_mainFiber = GetCurrentFiber();
    drawFade();
    drawToasts();
}
}
