// Wardrobe Studio: what the plugin draws itself: the screen fade, toasts (ws::notify) and the progress strip.
// The only file that draws. Colours, sizes and times come from theme.h and toaststyle.h. All rights reserved.
#include "ui.h"

#include <algorithm>
#include <cmath>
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
};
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
    for (auto it = g_toasts.rbegin(); it != g_toasts.rend(); ++it, ++local) {
        int place = shared ? -1 : local;
        for (const auto& p : places)
            if (p.first == it->key) { place = p.second; break; }
        if (place < 0) continue;
        const uint64_t left = it->until - t, age = t - it->born;
        const float in = age < TOAST_IN_MS ? float(age) / float(TOAST_IN_MS) : 1.f;
        const float ease = 1.f - (1.f - in) * (1.f - in);
        const float fade = std::min(ease, left < TOAST_FADE_MS ? float(left) / float(TOAST_FADE_MS) : 1.f);
        toaststyle::draw(it->text, place, ease, fade);
    }
    if (pgLive) {
        int place = shared ? -1 : int(g_toasts.size());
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
uint64_t g_fadeLast = 0;
void drawFade() {
    const uint64_t t = ws::now();
    const float step = float(t - g_fadeLast);
    g_fadeLast = t;
    if (g_fade < g_fadeTarget) g_fade = std::min(g_fadeTarget, g_fade + step / float(FADE_OUT_MS));
    else if (g_fade > g_fadeTarget) g_fade = std::max(g_fadeTarget, g_fade - step / float(FADE_IN_MS));
    if (g_fade <= 0.f) return;
    drawRect(0.f, 0.f, 1.f, 1.f, (kFadeColour << 8) | uint32_t(g_fade * 255.f + 0.5f));
}
void fade(bool black) {
    if (g_fade == g_fadeTarget) g_fadeLast = ws::now();
    g_fadeTarget = black ? 1.f : 0.f;
}
void blackNow() {
    g_fade = g_fadeTarget = 1.f;
    g_fadeLast = ws::now();
}
bool faded() { return g_fade >= 1.f; }

void toast(const std::string& msg) {
    if (msg.empty()) return;
    toaststyle::logoTexture = &logoTexture;
    std::lock_guard<std::mutex> lock(g_toastLock);
    static const bool boardCleared = (toastboard::clearOwner(toastboard::WardrobeStudio), true);
    (void)boardCleared;
    if (!g_toasts.empty() && g_toasts.back().text == msg) {
        g_toasts.back().until = ws::now() + TOAST_MS;
        toastboard::refresh(toastboard::WardrobeStudio, g_toasts.back().key, LONG64(TOAST_MS));
        return;
    }
    while (int(g_toasts.size()) >= TOAST_MAX) {
        toastboard::drop(toastboard::WardrobeStudio, g_toasts.front().key);
        g_toasts.pop_front();
    }
    g_toasts.push_back({msg, ws::now() + TOAST_MS, ++g_toastKey, ws::now()});
    toastboard::add(toastboard::WardrobeStudio, g_toastKey, LONG64(TOAST_MS));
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

void onKey(DWORD key, WORD, BYTE, BOOL, BOOL, BOOL, BOOL isUpNow) { nativeshop::onTurnKey(key, !isUpNow); }

void tick() {
    drawFade();
    drawToasts();
}
}
