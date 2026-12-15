// UiKit's overlay: the ViceHook fork's 2D overlay (src\overlay.cpp of the Wardrobe Studio fork of ViceHook, MIT,
// (c) 2026 Ethan Aldrich; see ..\NOTICE.md), moved out of the loader so our plugins run on any ViceHook.dll.
//
// The same method as the fork: a click-through, layered, topmost window owned by the game window, painted with
// Direct2D / DirectWrite into a premultiplied DIB and shown with UpdateLayeredWindow; hidden while nothing is drawn,
// repainted only when what is drawn changes. The paint code (Painter, fonts, outlines, images) is the fork's,
// unchanged.
//
// What is different, because UiKit is not the loader and does not see the loader's ticks:
// - One draw list per script ("plane", keyed by the script's fiber). A script's list is replaced when it calls
//   uiFrame (the plugins' WAIT does, right before scriptWait), as the fork replaced its one list at the end of each
//   tick. Planes are painted in the order they first drew, so plugins never interleave. A plane whose script stopped
//   publishing for a second while other scripts still run is left out (the fork cleared every list each tick).
// - The planes and textures of a plugin go when Windows unloads it (Insert reload): nothing is left on screen and no
//   texture is kept. uiFreeTexture frees one texture earlier.
// - Publishes of one tick are taken together (a 1 ms high-resolution wait after the first), so several plugins
//   drawing in the same tick cost one repaint, as in the fork.
// - Relative texture / font paths are relative to UiKit.dll's folder (the fork: ViceHook.dll's; both are mods\).
// - The window class is "ViceHookOverlay" like the loaders' own overlay, so a loader looking for the game window
//   (the largest window of the process, skipping that class) never takes ours for the game's.
#define UIKIT_BUILDING
#include <windows.h>
#include <d2d1.h>
#include <dwrite_3.h>
#include <wincodec.h>
#include <intrin.h>

#include <algorithm>
#include <atomic>
#include <cmath>
#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <tuple>
#include <utility>
#include <vector>

#include "internal.h"
#include "../../shared/uikit.h"

#pragma comment(lib, "d2d1.lib")
#pragma comment(lib, "dwrite.lib")
#pragma comment(lib, "windowscodecs.lib")

namespace {

enum Kind : int {
    RECT_, TEXT_, IMAGE_,
    ROUND_, OUTLINE_, GRADIENT_, CIRCLE_, LINE_, POLY_, SHADOW_,
    PUSH_XFORM_, POP_XFORM_, PUSH_CLIP_, POP_CLIP_,
    TEXT_OUTLINE_,  // x, y, size in h, thickness in t, stroke rgba, fill rgba2, flags in a
};
struct Item {
    Kind kind = RECT_;
    float x = 0, y = 0, w = 0, h = 0;  // text: x, y, max width, size; line: x1, y1, x2, y2; circle: cx, cy, -, -
    float r = 0;                       // corner radius / circle radius (window heights)
    float t = 0;                       // stroke thickness / shadow blur (window heights); transform: skew degrees
    float a = 0;                       // gradient angle / transform rotation, degrees
    uint32_t rgba = 0, rgba2 = 0;      // image: opacity in the low byte of rgba
    int align = 0;                     // text: 0 left, 1 centre, 2 right; image: texture id
    int weight = 600, stretch = 5;     // text: DirectWrite weight (100-900) and stretch (1-9)
    std::wstring str, font;
    std::vector<float> pts;            // polygon: x, y pairs
    bool operator==(const Item& o) const {
        return std::tie(kind, x, y, w, h, r, t, a, rgba, rgba2, align, weight, stretch, str, font, pts) ==
               std::tie(o.kind, o.x, o.y, o.w, o.h, o.r, o.t, o.a, o.rgba, o.rgba2, o.align, o.weight, o.stretch,
                        o.str, o.font, o.pts);
    }
};

// ---- planes: one per script ------------------------------------------------------------------------------------
constexpr size_t kMaxItems = 50000;  // a list that is never published (drawn outside a script) stops growing here
constexpr ULONGLONG kBlockMs = 500;  // input blocks lapse this long after the script's last frame
constexpr ULONGLONG kStaleMs = 1000; // a plane not published for this long, while others are, is left out

struct Plane {
    void* key = nullptr;
    HMODULE owner = nullptr;
    uint64_t order = 0;           // paint order: the owner's load order, then the order the plane first drew
    std::vector<Item> building;   // the script's own thread only
    std::vector<Item> published;  // under g_lock
    ULONGLONG at = 0;             // last uiFrame
    bool overflow = false;
    // input asked during the current frame, and live since the last uiFrame
    uint32_t blockNext = 0, padNext = 0, blockLive = 0, padLive = 0;
    uint64_t keyNext[4] = {}, keyLive[4] = {};
};

std::mutex g_lock;
std::vector<std::shared_ptr<Plane>> g_planes;  // in paint order (Plane::order)
// Load order of the modules loaded after UiKit (the loader loads the plugins, and they register their scripts, in
// that order, so this is the order the fork painted them in). Modules loaded before UiKit come after them, in the
// order they first drew. Under g_lock.
std::vector<std::pair<HMODULE, uint64_t>> g_loadOrder;
uint64_t g_loads, g_planesMade;
std::atomic<uint32_t> g_gen{1};                // bumped when planes are dropped
std::atomic<ULONGLONG> g_anyFrame{0};          // last uiFrame of any script (ticks are running)
bool g_dirty;
HANDLE g_wake;

struct PlaneCache {
    void* key = nullptr;
    uint32_t gen = 0;
    std::shared_ptr<Plane> p;
};
thread_local PlaneCache t_cache;

void* scriptKey() {
    if (IsThreadAFiber()) return GetCurrentFiber();
    return reinterpret_cast<void*>(0x1000000000000000ull | GetCurrentThreadId());
}

// The calling script's plane; created on first use when `create`. `ret`: an address in the caller's module.
Plane* plane(const void* ret, bool create) {
    void* key = scriptKey();
    const uint32_t gen = g_gen.load();
    if (t_cache.key == key && t_cache.gen == gen && t_cache.p) return t_cache.p.get();
    HMODULE owner = create ? ukModuleOf(ret) : nullptr;  // before the lock: it takes the loader lock
    std::lock_guard<std::mutex> lock(g_lock);
    for (auto& p : g_planes)
        if (p->key == key) {
            t_cache = {key, g_gen.load(), p};
            return p.get();
        }
    if (!create) return nullptr;
    auto p = std::make_shared<Plane>();
    p->key = key;
    p->owner = owner;
    p->at = GetTickCount64();
    uint64_t loaded = 0xFFFFFFFFull;
    for (auto& [m, n] : g_loadOrder)
        if (m == owner) loaded = n;
    p->order = (loaded << 32) | ++g_planesMade;
    g_planes.insert(std::upper_bound(g_planes.begin(), g_planes.end(), p,
                                     [](const std::shared_ptr<Plane>& a, const std::shared_ptr<Plane>& b) {
                                         return a->order < b->order;
                                     }),
                    p);
    t_cache = {key, g_gen.load(), p};
    return p.get();
}

void push(const void* ret, Item&& it) {
    Plane* p = plane(ret, true);
    if (p->building.size() >= kMaxItems) {
        if (!p->overflow) {
            p->overflow = true;
            ukLog("a draw list passed %zu items without uiFrame (drawn outside a script?): the rest is dropped", kMaxItems);
        }
        return;
    }
    p->building.push_back(std::move(it));
}

// The blocks of every plane still live, merged, handed to the input detours. Under g_lock.
void mergeBlocksLocked(ULONGLONG now) {
    uint32_t block = 0, pad = 0;
    uint64_t keys[4] = {};
    for (auto& p : g_planes) {
        if (now - p->at >= kBlockMs) continue;
        block |= p->blockLive;
        pad |= p->padLive;
        for (int i = 0; i < 4; i++) keys[i] |= p->keyLive[i];
    }
    inputSetBlocks(block, pad, keys);
}

// The game window's client size in pixels: the overlay thread keeps it, measureText and getOverlaySize read it.
std::atomic<int> g_winW{0}, g_winH{0};
std::atomic<HWND> g_overlayHwnd{nullptr};

// Textures: paths from uiCreateTexture (any thread), decoded and released on the overlay thread.
struct Texture {
    std::wstring path;
    HMODULE owner = nullptr;
    ID2D1Bitmap* bitmap = nullptr;
    bool failed = false;
    bool freed = false;
};
std::mutex g_texLock;
std::vector<Texture> g_textures;  // index = id; never reused

bool isWindowSkipped(HWND h) {
    wchar_t cls[64];
    GetClassNameW(h, cls, 64);
    if (wcscmp(cls, L"ConsoleWindowClass") == 0 || wcscmp(cls, L"ViceHookOverlay") == 0) return true;
    // Another click-through overlay (a layered, transparent window) is never the game's.
    const LONG_PTR ex = GetWindowLongPtrW(h, GWL_EXSTYLE);
    return (ex & WS_EX_LAYERED) && (ex & WS_EX_TRANSPARENT);
}

HWND findGameWindow() {
    struct Best { HWND hwnd; long area; } best{nullptr, 0};
    EnumWindows([](HWND h, LPARAM p) -> BOOL {
        DWORD pid = 0;
        GetWindowThreadProcessId(h, &pid);
        if (pid != GetCurrentProcessId() || !IsWindowVisible(h)) return TRUE;
        if (isWindowSkipped(h)) return TRUE;
        RECT r;
        GetClientRect(h, &r);
        long area = (r.right - r.left) * (r.bottom - r.top);
        auto b = reinterpret_cast<Best*>(p);
        if (area > b->area) *b = {h, area};
        return TRUE;
    }, reinterpret_cast<LPARAM>(&best));
    return best.hwnd;
}

// The window size, also before the overlay thread first painted (measureText from a plugin's first frame).
void windowSize(float& w, float& h) {
    w = float(g_winW.load());
    h = float(g_winH.load());
    if (w > 0 && h > 0) return;
    RECT r{};
    HWND g = findGameWindow();
    if (g && GetClientRect(g, &r) && r.right > 0 && r.bottom > 0) {
        g_winW = r.right;
        g_winH = r.bottom;
        w = float(r.right);
        h = float(r.bottom);
    } else {
        w = 1920.f;
        h = 1080.f;
    }
}

D2D1_COLOR_F colour(uint32_t rgba) {
    return D2D1::ColorF(((rgba >> 24) & 0xFF) / 255.f, ((rgba >> 16) & 0xFF) / 255.f, ((rgba >> 8) & 0xFF) / 255.f,
                        (rgba & 0xFF) / 255.f);
}

std::wstring resolve(const char* utf8Path) {
    std::wstring p = ukWide(utf8Path);
    bool relative = p.size() < 2 || (p[1] != L':' && p[0] != L'\\' && p[0] != L'/');
    if (relative) p = ukDir() + L"\\" + p;
    return p;
}

// ---- fonts ---------------------------------------------------------------------------------------------------------
// One DirectWrite factory for all threads (shared factories are thread-safe). The collection is the system fonts
// plus every file uiLoadFont added; null = the system fonts only. Text formats are cached per user (FormatCache).
std::mutex g_fontLock;
IDWriteFactory* g_dw = nullptr;
IDWriteFactory5* g_dw5 = nullptr;
IDWriteFontCollection1* g_fonts = nullptr;
std::vector<std::wstring> g_fontFiles;
std::atomic<int> g_fontGen{0};

IDWriteFactory* dwriteLocked() {
    if (!g_dw && SUCCEEDED(DWriteCreateFactory(DWRITE_FACTORY_TYPE_SHARED, __uuidof(IDWriteFactory),
                                               reinterpret_cast<IUnknown**>(&g_dw))))
        g_dw->QueryInterface(__uuidof(IDWriteFactory5), reinterpret_cast<void**>(&g_dw5));
    return g_dw;
}

bool rebuildFontsLocked() {
    if (!dwriteLocked() || !g_dw5) return false;  // before Windows 10 1703: system fonts only
    IDWriteFontSetBuilder* b0 = nullptr;
    IDWriteFontSetBuilder1* b1 = nullptr;
    IDWriteFontSet* sys = nullptr;
    IDWriteFontSet* set = nullptr;
    IDWriteFontCollection1* coll = nullptr;
    bool ok = false;
    if (SUCCEEDED(g_dw5->CreateFontSetBuilder(&b0)) &&
        SUCCEEDED(b0->QueryInterface(__uuidof(IDWriteFontSetBuilder1), reinterpret_cast<void**>(&b1)))) {
        for (auto& f : g_fontFiles) {
            IDWriteFontFile* file = nullptr;
            if (SUCCEEDED(g_dw5->CreateFontFileReference(f.c_str(), nullptr, &file))) {
                if (FAILED(b1->AddFontFile(file))) ukLog("loadFont: not a font file: %s", ukShowPath(f).c_str());
                file->Release();
            }
        }
        if (SUCCEEDED(g_dw5->GetSystemFontSet(&sys))) b1->AddFontSet(sys);
        ok = SUCCEEDED(b1->CreateFontSet(&set)) && SUCCEEDED(g_dw5->CreateFontCollectionFromFontSet(set, &coll));
    }
    if (ok) {
        if (g_fonts) g_fonts->Release();
        g_fonts = coll;
        ++g_fontGen;
    }
    if (set) set->Release();
    if (sys) sys->Release();
    if (b1) b1->Release();
    if (b0) b0->Release();
    return ok;
}

// Text formats by (font, weight, stretch, size): one cache for the overlay thread, one for measuring.
class FormatCache {
    struct Key {
        std::wstring font;
        int weight, stretch, q;  // q: size in quarter pixels
        bool operator<(const Key& o) const {
            return std::tie(font, weight, stretch, q) < std::tie(o.font, o.weight, o.stretch, o.q);
        }
    };
    struct Entry {
        IDWriteTextFormat* fmt = nullptr;
        IDWriteInlineObject* ellipsis = nullptr;
    };
    std::map<Key, Entry> m_;
    int gen_ = -1;

    void clear() {
        for (auto& [k, e] : m_) {
            if (e.ellipsis) e.ellipsis->Release();
            if (e.fmt) e.fmt->Release();
        }
        m_.clear();
    }

public:
    ~FormatCache() { clear(); }
    // A format and its "..." sign; the format's alignment and trimming are the caller's to set.
    IDWriteTextFormat* get(const std::wstring& font, int weight, int stretch, float px, IDWriteInlineObject** ellipsis) {
        std::lock_guard<std::mutex> lock(g_fontLock);
        if (gen_ != g_fontGen.load() || m_.size() > 256) {
            clear();
            gen_ = g_fontGen.load();
        }
        Key k{font.empty() ? L"Segoe UI" : font, std::clamp(weight, 1, 999), std::clamp(stretch, 1, 9),
              int(std::lround(px * 4.f))};
        auto it = m_.find(k);
        if (it == m_.end()) {
            Entry e;
            IDWriteFactory* dw = dwriteLocked();
            if (!dw || FAILED(dw->CreateTextFormat(k.font.c_str(), g_fonts, DWRITE_FONT_WEIGHT(k.weight),
                                                   DWRITE_FONT_STYLE_NORMAL, DWRITE_FONT_STRETCH(k.stretch),
                                                   float(k.q) / 4.f, L"en-us", &e.fmt)))
                return nullptr;
            e.fmt->SetWordWrapping(DWRITE_WORD_WRAPPING_NO_WRAP);
            dw->CreateEllipsisTrimmingSign(e.fmt, &e.ellipsis);
            it = m_.emplace(k, e).first;
        }
        if (ellipsis) *ellipsis = it->second.ellipsis;
        return it->second.fmt;
    }
};

// ---- images --------------------------------------------------------------------------------------------------------
ID2D1Bitmap* decode(ID2D1RenderTarget* rt, IWICImagingFactory* wic, const std::wstring& path) {
    IWICBitmapDecoder* dec = nullptr;
    IWICBitmapFrameDecode* frame = nullptr;
    IWICFormatConverter* conv = nullptr;
    ID2D1Bitmap* bmp = nullptr;
    if (wic && SUCCEEDED(wic->CreateDecoderFromFilename(path.c_str(), nullptr, GENERIC_READ,
                                                        WICDecodeMetadataCacheOnDemand, &dec)) &&
        SUCCEEDED(dec->GetFrame(0, &frame)) && SUCCEEDED(wic->CreateFormatConverter(&conv)) &&
        SUCCEEDED(conv->Initialize(frame, GUID_WICPixelFormat32bppPBGRA, WICBitmapDitherTypeNone, nullptr, 0,
                                   WICBitmapPaletteTypeMedianCut)))
        rt->CreateBitmapFromWicBitmap(conv, nullptr, &bmp);
    if (conv) conv->Release();
    if (frame) frame->Release();
    if (dec) dec->Release();
    return bmp;
}

ID2D1Bitmap* texture(ID2D1RenderTarget* rt, IWICImagingFactory* wic, int id) {
    std::wstring path;
    {
        std::lock_guard<std::mutex> lock(g_texLock);
        if (id < 0 || id >= static_cast<int>(g_textures.size())) return nullptr;
        auto& t = g_textures[id];
        if (t.freed) return nullptr;
        if (t.bitmap || t.failed) return t.bitmap;
        path = t.path;
    }
    ID2D1Bitmap* bmp = decode(rt, wic, path);
    if (!bmp) ukLog("could not decode texture %d (%s)", id, ukShowPath(path).c_str());
    std::lock_guard<std::mutex> lock(g_texLock);
    Texture& t = g_textures[id];
    if (t.freed) {  // freed while it was being decoded
        if (bmp) bmp->Release();
        return nullptr;
    }
    t.bitmap = bmp;
    t.failed = !bmp;
    return bmp;
}

// Overlay thread: releases the bitmaps of freed textures (Direct2D objects are released on the thread that uses them).
void releaseFreedTextures() {
    std::vector<ID2D1Bitmap*> gone;
    {
        std::lock_guard<std::mutex> lock(g_texLock);
        for (auto& t : g_textures)
            if (t.freed && t.bitmap) {
                gone.push_back(t.bitmap);
                t.bitmap = nullptr;
            }
    }
    for (auto* b : gone) b->Release();
}

// ---- outlined text (uiDrawTextOutline) -----------------------------------------------------------------------------
// Collects a glyph run's outline figure by figure, with each figure's signed area, so the holes (wound the other way
// from the outer contours) can be dropped.
class FigureSink : public ID2D1SimplifiedGeometrySink {
public:
    struct Seg {
        bool bez;
        D2D1_POINT_2F p[3];
    };
    struct Fig {
        D2D1_POINT_2F start;
        std::vector<Seg> segs;
        double area = 0;  // shoelace over the control points: enough to tell the winding
    };
    std::vector<Fig> figs;

    STDMETHOD_(ULONG, AddRef)() override { return 1; }
    STDMETHOD_(ULONG, Release)() override { return 1; }
    STDMETHOD(QueryInterface)(REFIID iid, void** out) override {
        if (iid == __uuidof(IUnknown) || iid == __uuidof(ID2D1SimplifiedGeometrySink)) {
            *out = this;
            return S_OK;
        }
        *out = nullptr;
        return E_NOINTERFACE;
    }
    STDMETHOD_(void, SetFillMode)(D2D1_FILL_MODE) override {}
    STDMETHOD_(void, SetSegmentFlags)(D2D1_PATH_SEGMENT) override {}
    STDMETHOD_(void, BeginFigure)(D2D1_POINT_2F p, D2D1_FIGURE_BEGIN) override {
        figs.push_back({p, {}, 0});
        last_ = p;
    }
    STDMETHOD_(void, AddLines)(const D2D1_POINT_2F* pts, UINT32 n) override {
        for (UINT32 i = 0; i < n; ++i) add({false, {pts[i], pts[i], pts[i]}}, 1);
    }
    STDMETHOD_(void, AddBeziers)(const D2D1_BEZIER_SEGMENT* b, UINT32 n) override {
        for (UINT32 i = 0; i < n; ++i) add({true, {b[i].point1, b[i].point2, b[i].point3}}, 3);
    }
    STDMETHOD_(void, EndFigure)(D2D1_FIGURE_END) override {
        if (!figs.empty()) figs.back().area += cross(last_, figs.back().start);
    }
    STDMETHOD(Close)() override { return S_OK; }

private:
    D2D1_POINT_2F last_{};
    static double cross(D2D1_POINT_2F a, D2D1_POINT_2F b) { return double(a.x) * b.y - double(b.x) * a.y; }
    void add(const Seg& s, int points) {
        if (figs.empty()) return;
        Fig& f = figs.back();
        for (int i = 0; i < points; ++i) {
            f.area += cross(last_, s.p[i]);
            last_ = s.p[i];
        }
        f.segs.push_back(s);
    }
};

// A font face for (family, weight, stretch) from the same collection uiDrawTextEx uses; Segoe UI when not found.
IDWriteFontFace* faceFor(const std::wstring& family, int weight, int stretch) {
    std::lock_guard<std::mutex> lock(g_fontLock);
    IDWriteFactory* dw = dwriteLocked();
    if (!dw) return nullptr;
    IDWriteFontCollection* coll = g_fonts;
    bool own = false;
    if (!coll) {
        if (FAILED(dw->GetSystemFontCollection(&coll))) return nullptr;
        own = true;
    }
    UINT32 idx = 0;
    BOOL exists = FALSE;
    auto find = [&](const wchar_t* n) { return SUCCEEDED(coll->FindFamilyName(n, &idx, &exists)) && exists; };
    IDWriteFontFace* face = nullptr;
    if (find(family.empty() ? L"Segoe UI" : family.c_str()) || find(L"Segoe UI")) {
        IDWriteFontFamily* fam = nullptr;
        IDWriteFont* font = nullptr;
        if (SUCCEEDED(coll->GetFontFamily(idx, &fam)) &&
            SUCCEEDED(fam->GetFirstMatchingFont(DWRITE_FONT_WEIGHT(std::clamp(weight, 1, 999)),
                                                DWRITE_FONT_STRETCH(std::clamp(stretch, 1, 9)),
                                                DWRITE_FONT_STYLE_NORMAL, &font)))
            font->CreateFontFace(&face);
        if (font) font->Release();
        if (fam) fam->Release();
    }
    if (own) coll->Release();
    return face;
}

// A text's outline in pixels, baseline at y 0, starting at x 0.
struct OutlineShape {
    ID2D1Geometry* g = nullptr;
    float width = 0, ascent = 0;
};

OutlineShape buildOutline(ID2D1Factory* d2d, const std::wstring& str, const std::wstring& family, int weight,
                          int stretch, float px, bool noHoles) {
    OutlineShape out;
    IDWriteFontFace* face = faceFor(family, weight, stretch);
    if (!face) return out;
    std::vector<UINT32> cps;
    for (size_t i = 0; i < str.size(); ++i) {
        const wchar_t c = str[i];
        if (IS_HIGH_SURROGATE(c) && i + 1 < str.size() && IS_LOW_SURROGATE(str[i + 1])) {
            cps.push_back(0x10000u + ((UINT32(c) - 0xD800u) << 10) + (UINT32(str[i + 1]) - 0xDC00u));
            ++i;
        } else {
            cps.push_back(c);
        }
    }
    const UINT32 n = UINT32(cps.size());
    std::vector<UINT16> glyphs(n);
    std::vector<DWRITE_GLYPH_METRICS> gm(n);
    std::vector<float> adv(n);
    DWRITE_FONT_METRICS fm{};
    face->GetMetrics(&fm);
    const float scale = fm.designUnitsPerEm ? px / fm.designUnitsPerEm : 0.f;
    FigureSink sink;
    if (scale > 0 && SUCCEEDED(face->GetGlyphIndices(cps.data(), n, glyphs.data())) &&
        SUCCEEDED(face->GetDesignGlyphMetrics(glyphs.data(), n, gm.data(), FALSE))) {
        for (UINT32 i = 0; i < n; ++i) out.width += adv[i] = gm[i].advanceWidth * scale;
        out.ascent = fm.ascent * scale;
        if (SUCCEEDED(face->GetGlyphRunOutline(px, glyphs.data(), adv.data(), nullptr, n, FALSE, FALSE, &sink))) {
            // The outer contours all wind like the biggest figure; holes wind the other way.
            double big = 0;
            for (auto& f : sink.figs)
                if (std::fabs(f.area) > std::fabs(big)) big = f.area;
            ID2D1PathGeometry* raw = nullptr;
            ID2D1GeometrySink* s = nullptr;
            if (SUCCEEDED(d2d->CreatePathGeometry(&raw)) && SUCCEEDED(raw->Open(&s))) {
                s->SetFillMode(D2D1_FILL_MODE_WINDING);
                for (auto& f : sink.figs) {
                    if (noHoles && (f.area > 0) != (big > 0)) continue;
                    s->BeginFigure(f.start, D2D1_FIGURE_BEGIN_FILLED);
                    for (auto& g : f.segs) {
                        if (g.bez) s->AddBezier(D2D1::BezierSegment(g.p[0], g.p[1], g.p[2]));
                        else s->AddLine(g.p[0]);
                    }
                    s->EndFigure(D2D1_FIGURE_END_CLOSED);
                }
                s->Close();
                s->Release();
                // Variable fonts overlap contours (a stem and a bowl): merged, so no seams show inside the letters.
                ID2D1PathGeometry* merged = nullptr;
                ID2D1GeometrySink* ms = nullptr;
                if (SUCCEEDED(d2d->CreatePathGeometry(&merged)) && SUCCEEDED(merged->Open(&ms))) {
                    const HRESULT hr = raw->Outline(nullptr, ms);
                    ms->Close();
                    ms->Release();
                    if (SUCCEEDED(hr)) out.g = merged, merged = nullptr;
                }
                if (merged) merged->Release();
                if (!out.g) out.g = raw, raw = nullptr;
            }
            if (raw) raw->Release();
        }
    }
    face->Release();
    return out;
}

// Built shapes, kept on the overlay thread (a logo is built once, not every repaint).
struct OutlineKey {
    std::wstring str, font;
    int weight, stretch, q, flags;
    bool operator<(const OutlineKey& o) const {
        return std::tie(str, font, weight, stretch, q, flags) < std::tie(o.str, o.font, o.weight, o.stretch, o.q, o.flags);
    }
};
std::map<OutlineKey, OutlineShape> g_outlines;
ID2D1Factory* g_outlineFactory = nullptr;
int g_outlineGen = -1;

const OutlineShape& outlineShape(ID2D1Factory* d2d, const Item& it, float px) {
    if (d2d != g_outlineFactory || g_outlineGen != g_fontGen.load() || g_outlines.size() > 64) {
        for (auto& [k, v] : g_outlines)
            if (v.g) v.g->Release();
        g_outlines.clear();
        g_outlineFactory = d2d;
        g_outlineGen = g_fontGen.load();
    }
    const int flags = int(it.a);
    OutlineKey k{it.str, it.font, it.weight, it.stretch, int(std::lround(px * 4.f)), flags};
    auto found = g_outlines.find(k);
    if (found == g_outlines.end())
        found = g_outlines.emplace(k, buildOutline(d2d, it.str, it.font, it.weight, it.stretch, px,
                                                   (flags & UI_OUTLINE_NO_HOLES) != 0)).first;
    return found->second;
}

// ---- painting ------------------------------------------------------------------------------------------------------
template <class T>
void release(T*& p) {
    if (p) p->Release();
    p = nullptr;
}

// Paints a draw list on a w x h target (between BeginDraw and EndDraw). The fork's Painter, unchanged.
class Painter {
public:
    Painter(ID2D1RenderTarget* rt, ID2D1Factory* d2d, IWICImagingFactory* wic, FormatCache& fmts, int w, int h)
        : rt_(rt), d2d_(d2d), wic_(wic), fmts_(fmts), W_(float(w)), H_(float(h)) {}

    void paint(const std::vector<Item>& items) {
        rt_->Clear(D2D1::ColorF(0, 0, 0, 0));
        rt_->CreateSolidColorBrush(D2D1::ColorF(1, 1, 1, 1), &brush_);
        if (!brush_) return;
        d2d_->CreateStrokeStyle(D2D1::StrokeStyleProperties(D2D1_CAP_STYLE_ROUND, D2D1_CAP_STYLE_ROUND,
                                                            D2D1_CAP_STYLE_ROUND, D2D1_LINE_JOIN_ROUND),
                                nullptr, 0, &round_);
        xf_.assign(1, D2D1::Matrix3x2F::Identity());
        rt_->SetTransform(xf_.back());
        for (auto& it : items) item(it);
        while (layers_ > 0) popLayer();
        rt_->SetTransform(D2D1::Matrix3x2F::Identity());
        release(round_);
        release(brush_);
    }

private:
    ID2D1RenderTarget* rt_;
    ID2D1Factory* d2d_;
    IWICImagingFactory* wic_;
    FormatCache& fmts_;
    float W_, H_;
    ID2D1SolidColorBrush* brush_ = nullptr;
    ID2D1StrokeStyle* round_ = nullptr;
    std::vector<D2D1::Matrix3x2F> xf_;
    int layers_ = 0;  // open clips and shadow masks

    D2D1_RECT_F box(const Item& it) const {
        return D2D1::RectF(it.x * W_, it.y * H_, (it.x + it.w) * W_, (it.y + it.h) * H_);
    }
    D2D1_ROUNDED_RECT rounded(const Item& it, float grow = 0.f) const {
        D2D1_RECT_F b = box(it);
        b.left -= grow, b.top -= grow, b.right += grow, b.bottom += grow;
        float r = std::max(0.f, it.r * H_ + grow);
        r = std::min(r, std::min(b.right - b.left, b.bottom - b.top) * 0.5f);
        return D2D1::RoundedRect(b, r, r);
    }
    ID2D1SolidColorBrush* solid(uint32_t rgba) {
        brush_->SetColor(colour(rgba));
        return brush_;
    }

    // A layer masked by a geometry in pixel space, under the current transform. Pop with popLayer.
    void pushLayer(ID2D1Geometry* mask) {
        const D2D1::Matrix3x2F cur = xf_.back();
        rt_->SetTransform(D2D1::Matrix3x2F::Identity());
        rt_->PushLayer(D2D1::LayerParameters(D2D1::InfiniteRect(), mask, D2D1_ANTIALIAS_MODE_PER_PRIMITIVE, cur),
                       nullptr);
        rt_->SetTransform(cur);
        ++layers_;
    }
    void popLayer() {
        if (layers_ <= 0) return;
        rt_->PopLayer();
        --layers_;
    }

    void item(const Item& it) {
        switch (it.kind) {
        case RECT_: rt_->FillRectangle(box(it), solid(it.rgba)); break;
        case TEXT_: text(it); break;
        case IMAGE_: image(it); break;
        case ROUND_: rt_->FillRoundedRectangle(rounded(it), solid(it.rgba)); break;
        case OUTLINE_: {
            const float t = std::max(0.5f, it.t * H_);
            D2D1_ROUNDED_RECT rr = rounded(it, -t * 0.5f);  // the stroke stays inside the box
            rt_->DrawRoundedRectangle(rr, solid(it.rgba), t);
            break;
        }
        case GRADIENT_: gradient(it); break;
        case CIRCLE_: {
            const float r = it.r * H_;
            D2D1_ELLIPSE e = D2D1::Ellipse(D2D1::Point2F(it.x * W_, it.y * H_), r, r);
            if (it.t > 0) {
                const float t = std::max(0.5f, it.t * H_);
                e.radiusX -= t * 0.5f, e.radiusY -= t * 0.5f;
                rt_->DrawEllipse(e, solid(it.rgba), t);
            } else {
                rt_->FillEllipse(e, solid(it.rgba));
            }
            break;
        }
        case LINE_:
            rt_->DrawLine(D2D1::Point2F(it.x * W_, it.y * H_), D2D1::Point2F(it.w * W_, it.h * H_), solid(it.rgba),
                          std::max(0.5f, it.t * H_), round_);
            break;
        case POLY_: polygon(it); break;
        case SHADOW_: shadow(it); break;
        case PUSH_XFORM_: {
            const D2D1_POINT_2F c = D2D1::Point2F(it.x * W_, it.y * H_);
            xf_.push_back(D2D1::Matrix3x2F::Skew(it.t, 0.f, c) * D2D1::Matrix3x2F::Rotation(it.a, c) * xf_.back());
            rt_->SetTransform(xf_.back());
            break;
        }
        case POP_XFORM_:
            if (xf_.size() > 1) xf_.pop_back();
            rt_->SetTransform(xf_.back());
            break;
        case PUSH_CLIP_: {
            ID2D1RoundedRectangleGeometry* g = nullptr;
            if (SUCCEEDED(d2d_->CreateRoundedRectangleGeometry(rounded(it), &g))) {
                pushLayer(g);
                g->Release();
            } else {
                pushLayer(nullptr);  // keeps push and pop paired
            }
            break;
        }
        case POP_CLIP_: popLayer(); break;
        case TEXT_OUTLINE_: textOutline(it); break;
        }
    }

    void textOutline(const Item& it) {
        const float px = std::max(6.f, it.h * H_);
        const OutlineShape& sh = outlineShape(d2d_, it, px);
        if (!sh.g) return;
        float x = it.x * W_;
        if (it.align == 1) x -= sh.width * 0.5f;
        else if (it.align == 2) x -= sh.width;
        const D2D1::Matrix3x2F cur = xf_.back();
        rt_->SetTransform(D2D1::Matrix3x2F::Translation(x, it.y * H_ + sh.ascent) * cur);
        if (it.rgba2 & 0xFF) rt_->FillGeometry(sh.g, solid(it.rgba2));
        if (it.t > 0 && (it.rgba & 0xFF)) rt_->DrawGeometry(sh.g, solid(it.rgba), std::max(0.5f, it.t * H_), round_);
        rt_->SetTransform(cur);
    }

    void text(const Item& it) {
        const float px = std::max(6.f, it.h * H_);
        IDWriteInlineObject* ellipsis = nullptr;
        IDWriteTextFormat* fmt = fmts_.get(it.font, it.weight, it.stretch, px, &ellipsis);
        if (!fmt) return;
        const float x = it.x * W_, y = it.y * H_, maxW = it.w > 0 ? it.w * W_ : 0.f;
        // The 0.5 box: left from x, centred on x or ending at x, as wide as the window (or maxW).
        const float span = maxW > 0 ? maxW : W_;
        D2D1_RECT_F b = it.align == 1   ? D2D1::RectF(x - span * (maxW > 0 ? 0.5f : 1.f), y,
                                                      x + span * (maxW > 0 ? 0.5f : 1.f), y + px * 2)
                        : it.align == 2 ? D2D1::RectF(x - span, y, x, y + px * 2)
                                        : D2D1::RectF(x, y, x + span, y + px * 2);
        fmt->SetTextAlignment(it.align == 1   ? DWRITE_TEXT_ALIGNMENT_CENTER
                              : it.align == 2 ? DWRITE_TEXT_ALIGNMENT_TRAILING
                                              : DWRITE_TEXT_ALIGNMENT_LEADING);
        DWRITE_TRIMMING trim{maxW > 0 ? DWRITE_TRIMMING_GRANULARITY_CHARACTER : DWRITE_TRIMMING_GRANULARITY_NONE, 0, 0};
        fmt->SetTrimming(&trim, maxW > 0 ? ellipsis : nullptr);
        rt_->DrawText(it.str.c_str(), static_cast<UINT32>(it.str.size()), fmt, b, solid(it.rgba),
                      maxW > 0 ? D2D1_DRAW_TEXT_OPTIONS_CLIP : D2D1_DRAW_TEXT_OPTIONS_NONE);
    }

    void image(const Item& it) {
        ID2D1Bitmap* bmp = texture(rt_, wic_, it.align);
        if (!bmp) return;
        D2D1_SIZE_F sz = bmp->GetSize();
        float x = it.x * W_, y = it.y * H_, bw = it.w * W_;
        float bh = it.h > 0 ? it.h * H_ : sz.width > 0 ? bw * sz.height / sz.width : 0;
        const float opacity = (it.rgba & 0xFF) / 255.f;
        if (it.r <= 0 || sz.width <= 0 || sz.height <= 0) {
            rt_->DrawBitmap(bmp, D2D1::RectF(x, y, x + bw, y + bh), opacity, D2D1_BITMAP_INTERPOLATION_MODE_LINEAR);
            return;
        }
        ID2D1BitmapBrush* bb = nullptr;
        if (FAILED(rt_->CreateBitmapBrush(bmp, &bb))) return;
        bb->SetTransform(D2D1::Matrix3x2F::Scale(bw / sz.width, bh / sz.height) * D2D1::Matrix3x2F::Translation(x, y));
        bb->SetOpacity(opacity);
        bb->SetInterpolationMode(D2D1_BITMAP_INTERPOLATION_MODE_LINEAR);
        const float r = std::min(it.r * H_, std::min(bw, bh) * 0.5f);
        rt_->FillRoundedRectangle(D2D1::RoundedRect(D2D1::RectF(x, y, x + bw, y + bh), r, r), bb);
        bb->Release();
    }

    void gradient(const Item& it) {
        D2D1_GRADIENT_STOP stops[2] = {{0.f, colour(it.rgba)}, {1.f, colour(it.rgba2)}};
        ID2D1GradientStopCollection* sc = nullptr;
        ID2D1LinearGradientBrush* gb = nullptr;
        if (FAILED(rt_->CreateGradientStopCollection(stops, 2, &sc))) return;
        const D2D1_RECT_F b = box(it);
        const float cx = (b.left + b.right) * 0.5f, cy = (b.top + b.bottom) * 0.5f;
        const float rad = it.a * 3.14159265f / 180.f, dx = std::cos(rad), dy = std::sin(rad);
        const float half = std::fabs((b.right - b.left) * 0.5f * dx) + std::fabs((b.bottom - b.top) * 0.5f * dy);
        if (SUCCEEDED(rt_->CreateLinearGradientBrush(
                D2D1::LinearGradientBrushProperties(D2D1::Point2F(cx - dx * half, cy - dy * half),
                                                    D2D1::Point2F(cx + dx * half, cy + dy * half)),
                sc, &gb))) {
            if (it.r > 0) rt_->FillRoundedRectangle(rounded(it), gb);
            else rt_->FillRectangle(b, gb);
            gb->Release();
        }
        sc->Release();
    }

    void polygon(const Item& it) {
        if (it.pts.size() < 6) return;
        ID2D1PathGeometry* g = nullptr;
        ID2D1GeometrySink* s = nullptr;
        if (FAILED(d2d_->CreatePathGeometry(&g))) return;
        if (SUCCEEDED(g->Open(&s))) {
            s->BeginFigure(D2D1::Point2F(it.pts[0] * W_, it.pts[1] * H_), D2D1_FIGURE_BEGIN_FILLED);
            for (size_t i = 2; i + 1 < it.pts.size(); i += 2) s->AddLine(D2D1::Point2F(it.pts[i] * W_, it.pts[i + 1] * H_));
            s->EndFigure(D2D1_FIGURE_END_CLOSED);
            s->Close();
            s->Release();
            rt_->FillGeometry(g, solid(it.rgba));
        }
        g->Release();
    }

    // A soft shadow around a rounded box: rings growing out to `blur`, each faint, drawn only outside the box so a
    // see-through box on top doesn't show it underneath.
    void shadow(const Item& it) {
        const float blur = std::max(1.f, it.t * H_);
        ID2D1RoundedRectangleGeometry* inner = nullptr;
        ID2D1RectangleGeometry* outer = nullptr;
        ID2D1PathGeometry* ring = nullptr;
        ID2D1GeometrySink* s = nullptr;
        D2D1_RECT_F ob = box(it);
        ob.left -= blur * 1.5f, ob.top -= blur * 1.5f, ob.right += blur * 1.5f, ob.bottom += blur * 1.5f;
        bool masked = SUCCEEDED(d2d_->CreateRoundedRectangleGeometry(rounded(it), &inner)) &&
                      SUCCEEDED(d2d_->CreateRectangleGeometry(ob, &outer)) &&
                      SUCCEEDED(d2d_->CreatePathGeometry(&ring)) && SUCCEEDED(ring->Open(&s)) &&
                      SUCCEEDED(outer->CombineWithGeometry(inner, D2D1_COMBINE_MODE_EXCLUDE, nullptr, s));
        if (s) {
            s->Close();
            s->Release();
        }
        if (masked) pushLayer(ring);
        constexpr int kRings = 8;
        const uint32_t a = it.rgba & 0xFF;
        const uint32_t each = std::max(1u, uint32_t(std::lround(a * 1.6f / kRings)));
        for (int i = kRings; i >= 1; --i) {
            const float grow = blur * float(i) / kRings;
            rt_->FillRoundedRectangle(rounded(it, grow), solid((it.rgba & 0xFFFFFF00u) | std::min(255u, each)));
        }
        if (masked) popLayer();
        release(ring);
        release(outer);
        release(inner);
    }
};

// What the overlay shows now: every plane's published list, in plane order, leaving out planes that stopped while
// others still run. Under g_lock. The signature names the planes taken, to notice when one drops out or comes back.
bool shownLocked(const Plane& p, ULONGLONG now, bool ticking) {
    return !p.published.empty() && !(ticking && now - p.at >= kStaleMs);
}
uint64_t signatureLocked(ULONGLONG now) {
    const bool ticking = now - g_anyFrame.load() < 250;
    uint64_t sig = 1469598103934665603ull;
    for (auto& p : g_planes)
        if (shownLocked(*p, now, ticking)) sig = (sig ^ reinterpret_cast<uintptr_t>(p.get())) * 1099511628211ull;
    return sig;
}
void composeLocked(std::vector<Item>& out, ULONGLONG now) {
    const bool ticking = now - g_anyFrame.load() < 250;
    out.clear();
    for (auto& p : g_planes)
        if (shownLocked(*p, now, ticking)) out.insert(out.end(), p->published.begin(), p->published.end());
}

// Waits about a millisecond, so the publishes of one tick (several scripts) are painted once.
void settle() {
    static HANDLE timer = CreateWaitableTimerExW(nullptr, nullptr, 0x00000002 /* HIGH_RESOLUTION */, TIMER_ALL_ACCESS);
    if (!timer) return;
    LARGE_INTEGER due;
    due.QuadPart = -10000;  // 1 ms
    if (SetWaitableTimer(timer, &due, 0, nullptr, nullptr, FALSE)) WaitForSingleObject(timer, 20);
}

HINSTANCE selfInstance() {
    HMODULE m = nullptr;
    GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                       reinterpret_cast<LPCWSTR>(&selfInstance), &m);
    return m;
}

DWORD WINAPI overlayThread(void*) {
    WNDCLASSW wc{};
    wc.lpfnWndProc = DefWindowProcW;
    wc.hInstance = selfInstance();
    wc.lpszClassName = L"ViceHookOverlay";
    RegisterClassW(&wc);

    // Direct2D is set up at the FIRST PAINT, not here. This thread starts in DllMain, and larp loads UiKit.dll with
    // the other mods\ DLLs before the game image is mapped. A hardware DC render target makes a D3D device, which
    // loads the GPU driver's user-mode DLLs (NVIDIA: nvgpucomp64.dll ~105 MB, nvwgf2umx.dll ~86 MB). The fork
    // ViceHook.dll takes the first module of 64 MB or more for the game image, so its pack group runner then never
    // hooked and our pack's item database was not loaded: the Wardrobe Studio shop page opened with no menu
    //. The fork's own overlay started only after the game image was found;
    // a first paint comes from a plugin's tick, so it is always later than that, as before.
    ID2D1Factory* d2d = nullptr;
    IWICImagingFactory* wic = nullptr;
    ID2D1DCRenderTarget* rt = nullptr;
    bool d2dTried = false;
    auto startD2D = [&]() -> bool {
        d2dTried = true;
        bool fontsOk;
        {
            std::lock_guard<std::mutex> lock(g_fontLock);
            fontsOk = dwriteLocked() != nullptr;
        }
        if (FAILED(D2D1CreateFactory(D2D1_FACTORY_TYPE_SINGLE_THREADED, &d2d)) || !fontsOk) {
            ukLog("Direct2D unavailable, drawing is off");
            return false;
        }
        if (FAILED(CoInitializeEx(nullptr, COINIT_MULTITHREADED)) ||
            FAILED(CoCreateInstance(CLSID_WICImagingFactory, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&wic))))
            ukLog("no Windows Imaging Component, images are off");
        auto props = D2D1::RenderTargetProperties(D2D1_RENDER_TARGET_TYPE_DEFAULT,
                                                  D2D1::PixelFormat(DXGI_FORMAT_B8G8R8A8_UNORM, D2D1_ALPHA_MODE_PREMULTIPLIED));
        if (FAILED(d2d->CreateDCRenderTarget(&props, &rt))) {
            rt = nullptr;
            ukLog("no Direct2D DC target, drawing is off");
            return false;
        }
        rt->SetTextAntialiasMode(D2D1_TEXT_ANTIALIAS_MODE_GRAYSCALE);
        return true;
    };
    FormatCache fmts;

    HWND overlay = nullptr, owner = nullptr;
    HDC mem = CreateCompatibleDC(nullptr);
    HBITMAP dib = nullptr;
    int dibW = 0, dibH = 0;
    bool shown = false;
    int layer = -1;  // 1 topmost, 0 just above the game
    POINT lastOrg{};
    uint64_t lastSig = 0;
    std::vector<Item> items;

    for (;;) {
        if (WaitForSingleObject(g_wake, 250) == WAIT_OBJECT_0) settle();
        MSG m;
        while (PeekMessageW(&m, nullptr, 0, 0, PM_REMOVE)) DispatchMessageW(&m);
        releaseFreedTextures();
        bool dirty;
        {
            std::lock_guard<std::mutex> lock(g_lock);
            const ULONGLONG now = GetTickCount64();
            const uint64_t sig = signatureLocked(now);
            dirty = g_dirty || sig != lastSig;
            g_dirty = false;
            lastSig = sig;
            if (dirty) composeLocked(items, now);  // copied only when it changed, as the fork did
        }
        if (!owner || !IsWindow(owner)) {
            owner = findGameWindow();
            if (overlay) DestroyWindow(overlay);
            overlay = nullptr;
            g_overlayHwnd = nullptr;
            if (!owner) continue;
            overlay = CreateWindowExW(WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW |
                                          WS_EX_TOPMOST,
                                      L"ViceHookOverlay", L"UiKit", WS_POPUP, 0, 0, 1, 1, owner, nullptr,
                                      wc.hInstance, nullptr);
            g_overlayHwnd = overlay;
            shown = false;
            ukLog("%s, overlay on window %p", UIKIT_VERSION_STRING, static_cast<void*>(owner));
        }
        RECT cr;
        GetClientRect(owner, &cr);
        if (cr.right > 0 && cr.bottom > 0) {
            g_winW = cr.right;
            g_winH = cr.bottom;
        }
        if (items.empty() || IsIconic(owner)) {
            if (shown) ShowWindow(overlay, SW_HIDE);
            shown = false;
            continue;
        }
        if (!rt && (d2dTried || !startD2D())) continue;  // the first paint makes the Direct2D target (see above)
        // Tabbed out, the menus still work by pad, so the overlay stays: on top of everything while the game is in
        // front, otherwise just above the game window (an owned window stays above its owner), so other programs
        // in front still cover it.
        {
            const bool front = GetForegroundWindow() == owner || (GetWindowLongW(owner, GWL_EXSTYLE) & WS_EX_TOPMOST);
            if (int(front) != layer || !shown) {
                layer = front;
                constexpr UINT kFlags = SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_NOOWNERZORDER;
                if (front) {
                    SetWindowPos(overlay, HWND_TOPMOST, 0, 0, 0, 0, kFlags);
                } else {
                    HWND above = GetWindow(owner, GW_HWNDPREV);
                    SetWindowPos(overlay, HWND_NOTOPMOST, 0, 0, 0, 0, kFlags);
                    if (above && above != overlay) SetWindowPos(overlay, above, 0, 0, 0, 0, kFlags);
                }
            }
        }
        POINT org{0, 0};
        ClientToScreen(owner, &org);
        int w = cr.right, h = cr.bottom;
        if (w <= 0 || h <= 0) continue;
        // Repaint on a new list, on coming back into view, or when the window moved or resized.
        bool moved = org.x != lastOrg.x || org.y != lastOrg.y || w != dibW || h != dibH;
        lastOrg = org;
        if (!dirty && shown && !moved) continue;
        if (w != dibW || h != dibH) {
            if (dib) DeleteObject(dib);
            BITMAPINFO bi{};
            bi.bmiHeader = {sizeof(BITMAPINFOHEADER), w, -h, 1, 32, BI_RGB};
            void* bits = nullptr;
            dib = CreateDIBSection(mem, &bi, DIB_RGB_COLORS, &bits, nullptr, 0);
            SelectObject(mem, dib);
            dibW = w;
            dibH = h;
        }
        RECT all{0, 0, w, h};
        rt->BindDC(mem, &all);
        rt->BeginDraw();
        Painter(rt, d2d, wic, fmts, w, h).paint(items);
        rt->EndDraw();

        POINT src{0, 0};
        SIZE size{w, h};
        BLENDFUNCTION blend{AC_SRC_OVER, 0, 255, AC_SRC_ALPHA};
        UpdateLayeredWindow(overlay, nullptr, &org, &size, mem, &src, 0, &blend, ULW_ALPHA);
        if (!shown) ShowWindow(overlay, SW_SHOWNOACTIVATE);
        shown = true;
    }
}

bool visible(uint32_t rgba) { return (rgba & 0xFF) != 0; }

Item shape(Kind k, float x, float y, float w, float h, float r, uint32_t rgba) {
    Item it;
    it.kind = k, it.x = x, it.y = y, it.w = w, it.h = h, it.r = r, it.rgba = rgba;
    return it;
}

// Text measuring: a width per (text, font, weight, stretch, size in pixels), kept until the fonts or the window
// change. Any script thread (one lock).
std::mutex g_measureLock;
std::map<std::tuple<std::wstring, std::wstring, int, int, int>, float> g_measured;
int g_measuredGen = -1;
float g_measuredH = 0;

void textItem(const void* ret, const char* utf8, float x, float y, float size, uint32_t rgba, int align,
              const char* font, int weight, int stretch, float maxWidth) {
    if (!utf8 || !*utf8 || !visible(rgba)) return;
    Item it = shape(TEXT_, x, y, std::max(0.f, maxWidth), size, 0, rgba);
    it.align = align;
    it.str = ukWide(utf8);
    if (font && *font) it.font = ukWide(font);
    it.weight = weight > 0 ? weight : 600;
    it.stretch = stretch > 0 ? stretch : 5;
    push(ret, std::move(it));
}

void imageItem(const void* ret, int texture, float x, float y, float w, float h, float opacity, float radius) {
    auto a = static_cast<uint32_t>(std::clamp(opacity, 0.f, 1.f) * 255.f + 0.5f);
    if (texture < 0 || a == 0) return;
    Item it = shape(IMAGE_, x, y, w, h, radius, a);
    it.align = texture;
    push(ret, std::move(it));
}

}  // namespace

void overlayStart() {
    g_wake = CreateEventW(nullptr, FALSE, FALSE, nullptr);
    if (HANDLE t = CreateThread(nullptr, 0, overlayThread, nullptr, 0, nullptr)) CloseHandle(t);
}

// Under the loader lock (DLL load notification): notes the load order.
void overlayModuleLoaded(HMODULE m) {
    std::lock_guard<std::mutex> lock(g_lock);
    for (auto& e : g_loadOrder)
        if (e.first == m) {
            e.second = ++g_loads;
            return;
        }
    g_loadOrder.emplace_back(m, ++g_loads);
}

// Under the loader lock (DLL unload notification): drops the module's planes and textures.
void overlayModuleUnloaded(HMODULE m) {
    bool any = false;
    {
        std::lock_guard<std::mutex> lock(g_lock);
        const size_t before = g_planes.size();
        g_planes.erase(std::remove_if(g_planes.begin(), g_planes.end(),
                                      [&](const std::shared_ptr<Plane>& p) { return p->owner == m; }),
                       g_planes.end());
        if (g_planes.size() != before) {
            any = true;
            g_gen++;
            g_dirty = true;
            mergeBlocksLocked(GetTickCount64());
        }
    }
    {
        std::lock_guard<std::mutex> lock(g_texLock);
        for (auto& t : g_textures)
            if (t.owner == m && !t.freed) {
                t.freed = true;
                t.path.clear();
                any = true;
            }
    }
    if (any && g_wake) SetEvent(g_wake);
}

// ---- frame -----------------------------------------------------------------------------------------------------
UIKIT_API void uiFrame() {
    const ULONGLONG now = GetTickCount64();
    g_anyFrame = now;
    Plane* p = plane(_ReturnAddress(), false);
    if (!p) return;  // this script never drew nor blocked anything
    bool wake = false;
    {
        std::lock_guard<std::mutex> lock(g_lock);
        if (p->building != p->published) {
            p->published.swap(p->building);
            g_dirty = wake = true;
        } else if (now - p->at >= kStaleMs) {
            wake = true;  // was left out as stale: show it again
        }
        p->building.clear();
        p->overflow = false;
        p->at = now;
        const bool blocked = p->blockLive | p->padLive | p->blockNext | p->padNext |
                             p->keyLive[0] | p->keyLive[1] | p->keyLive[2] | p->keyLive[3] |
                             p->keyNext[0] | p->keyNext[1] | p->keyNext[2] | p->keyNext[3];
        p->blockLive = p->blockNext;
        p->padLive = p->padNext;
        p->blockNext = p->padNext = 0;
        for (int i = 0; i < 4; i++) {
            p->keyLive[i] = p->keyNext[i];
            p->keyNext[i] = 0;
        }
        if (blocked) mergeBlocksLocked(now);
    }
    if (wake) SetEvent(g_wake);
}

// ---- input asks (kept per script, made live at its uiFrame) ----------------------------------------------------
UIKIT_API void uiBlockGameInput(uint32_t what) {
    inputWant((what & UI_BLOCK_KEYBOARD) != 0, (what & UI_BLOCK_PAD_NAV) != 0);
    Plane* p = plane(_ReturnAddress(), true);
    p->blockNext |= what & UI_BLOCK_KEYBOARD;
    if (what & UI_BLOCK_PAD_NAV)
        p->padNext |= 0x0001 | 0x0002 | 0x0004 | 0x0008 | 0x1000 | 0x2000;  // d-pad, A, B (XINPUT_GAMEPAD_*)
}
UIKIT_API void uiBlockGameKey(int vk) {
    if (vk <= 0 || vk >= 256) return;
    inputWant(true, false);
    Plane* p = plane(_ReturnAddress(), true);
    p->keyNext[vk >> 6] |= 1ull << (vk & 63);
}
UIKIT_API void uiBlockGamePad(uint32_t buttons) {
    inputWant(false, buttons != 0);
    Plane* p = plane(_ReturnAddress(), true);
    p->padNext |= buttons;
}

// ---- drawing ---------------------------------------------------------------------------------------------------
UIKIT_API void uiDrawRect(float x, float y, float w, float h, uint32_t rgba) {
    if (!visible(rgba)) return;
    push(_ReturnAddress(), shape(RECT_, x, y, w, h, 0, rgba));
}

UIKIT_API void uiDrawText(const char* utf8, float x, float y, float size, uint32_t rgba, int align) {
    textItem(_ReturnAddress(), utf8, x, y, size, rgba, align, nullptr, 600, 5, 0);
}

UIKIT_API void uiDrawRoundRect(float x, float y, float w, float h, float radius, uint32_t rgba) {
    if (!visible(rgba)) return;
    push(_ReturnAddress(), shape(ROUND_, x, y, w, h, radius, rgba));
}

UIKIT_API void uiDrawRoundRectOutline(float x, float y, float w, float h, float radius, float thickness, uint32_t rgba) {
    if (!visible(rgba) || thickness <= 0) return;
    Item it = shape(OUTLINE_, x, y, w, h, radius, rgba);
    it.t = thickness;
    push(_ReturnAddress(), std::move(it));
}

UIKIT_API void uiDrawGradient(float x, float y, float w, float h, float radius, uint32_t from, uint32_t to,
                              float angleDegrees) {
    if (!visible(from) && !visible(to)) return;
    Item it = shape(GRADIENT_, x, y, w, h, radius, from);
    it.rgba2 = to;
    it.a = angleDegrees;
    push(_ReturnAddress(), std::move(it));
}

UIKIT_API void uiDrawCircle(float cx, float cy, float radius, float thickness, uint32_t rgba) {
    if (!visible(rgba) || radius <= 0) return;
    Item it = shape(CIRCLE_, cx, cy, 0, 0, radius, rgba);
    it.t = thickness;
    push(_ReturnAddress(), std::move(it));
}

UIKIT_API void uiDrawLine(float x1, float y1, float x2, float y2, float thickness, uint32_t rgba) {
    if (!visible(rgba) || thickness <= 0) return;
    Item it = shape(LINE_, x1, y1, x2, y2, 0, rgba);
    it.t = thickness;
    push(_ReturnAddress(), std::move(it));
}

UIKIT_API void uiDrawPolygon(const float* xy, int points, uint32_t rgba) {
    if (!visible(rgba) || !xy || points < 3) return;
    Item it = shape(POLY_, 0, 0, 0, 0, 0, rgba);
    it.pts.assign(xy, xy + size_t(points) * 2);
    push(_ReturnAddress(), std::move(it));
}

UIKIT_API void uiDrawShadow(float x, float y, float w, float h, float radius, float blur, uint32_t rgba) {
    if (!visible(rgba) || blur <= 0) return;
    Item it = shape(SHADOW_, x, y, w, h, radius, rgba);
    it.t = blur;
    push(_ReturnAddress(), std::move(it));
}

UIKIT_API void uiDrawTextEx(const char* utf8, float x, float y, float size, uint32_t rgba, int align, const char* font,
                            int weight, int stretch, float maxWidth) {
    textItem(_ReturnAddress(), utf8, x, y, size, rgba, align, font, weight, stretch, maxWidth);
}

UIKIT_API void uiDrawTextOutline(const char* utf8, float x, float y, float size, float thickness, uint32_t stroke,
                                 uint32_t fill, int align, const char* font, int weight, int stretch, int flags) {
    if (!utf8 || !*utf8 || (!visible(stroke) && !visible(fill))) return;
    Item it = shape(TEXT_OUTLINE_, x, y, 0, size, 0, stroke);
    it.t = std::max(0.f, thickness);
    it.rgba2 = fill;
    it.a = float(flags);
    it.align = align;
    it.str = ukWide(utf8);
    if (font && *font) it.font = ukWide(font);
    it.weight = weight > 0 ? weight : 600;
    it.stretch = stretch > 0 ? stretch : 5;
    push(_ReturnAddress(), std::move(it));
}

UIKIT_API void uiPushTransform(float rotateDegrees, float skewXDegrees, float cx, float cy) {
    Item it = shape(PUSH_XFORM_, cx, cy, 0, 0, 0, 0);
    it.a = rotateDegrees;
    it.t = skewXDegrees;
    push(_ReturnAddress(), std::move(it));
}

UIKIT_API void uiPopTransform() { push(_ReturnAddress(), shape(POP_XFORM_, 0, 0, 0, 0, 0, 0)); }

UIKIT_API void uiPushClip(float x, float y, float w, float h, float radius) {
    push(_ReturnAddress(), shape(PUSH_CLIP_, x, y, w, h, radius, 0));
}

UIKIT_API void uiPopClip() { push(_ReturnAddress(), shape(POP_CLIP_, 0, 0, 0, 0, 0, 0)); }

// ---- images ----------------------------------------------------------------------------------------------------
UIKIT_API int uiCreateTexture(const char* utf8Path) {
    if (!utf8Path) return -1;
    const std::wstring p = resolve(utf8Path);
    if (GetFileAttributesW(p.c_str()) == INVALID_FILE_ATTRIBUTES) {
        ukLog("createTexture: no file %s", ukShowPath(p).c_str());
        return -1;
    }
    HMODULE owner = ukModuleOf(_ReturnAddress());
    std::lock_guard<std::mutex> lock(g_texLock);
    Texture t;
    t.path = p;
    t.owner = owner;
    g_textures.push_back(std::move(t));
    return static_cast<int>(g_textures.size() - 1);
}

UIKIT_API void uiFreeTexture(int texture) {
    {
        std::lock_guard<std::mutex> lock(g_texLock);
        if (texture < 0 || texture >= static_cast<int>(g_textures.size()) || g_textures[texture].freed) return;
        g_textures[texture].freed = true;
        g_textures[texture].path.clear();
    }
    // The bitmap is released on the overlay thread (within 250 ms, or at its next paint).
}

UIKIT_API void uiDrawImage(int texture, float x, float y, float w, float h, float opacity) {
    imageItem(_ReturnAddress(), texture, x, y, w, h, opacity, 0);
}

UIKIT_API void uiDrawImageEx(int texture, float x, float y, float w, float h, float opacity, float radius) {
    imageItem(_ReturnAddress(), texture, x, y, w, h, opacity, radius);
}

// ---- text ------------------------------------------------------------------------------------------------------
UIKIT_API float uiMeasureText(const char* utf8, float size, const char* font, int weight, int stretch) {
    if (!utf8 || !*utf8) return 0.f;
    float w, h;
    windowSize(w, h);
    const float px = std::max(6.f, size * h);
    const std::wstring s = ukWide(utf8), f = font && *font ? ukWide(font) : std::wstring();
    weight = weight > 0 ? weight : 600;
    stretch = stretch > 0 ? stretch : 5;
    std::lock_guard<std::mutex> lock(g_measureLock);
    if (g_measuredGen != g_fontGen.load() || g_measuredH != h || g_measured.size() > 4096) {
        g_measured.clear();
        g_measuredGen = g_fontGen.load();
        g_measuredH = h;
    }
    auto key = std::make_tuple(s, f, weight, stretch, int(std::lround(px * 4.f)));
    auto found = g_measured.find(key);
    float px_w = 0.f;
    if (found != g_measured.end()) {
        px_w = found->second;
    } else {
        static FormatCache fmts;  // the measuring cache (under g_measureLock)
        IDWriteTextFormat* fmt = fmts.get(f, weight, stretch, px, nullptr);
        IDWriteTextLayout* layout = nullptr;
        IDWriteFactory* dw;
        {
            std::lock_guard<std::mutex> fl(g_fontLock);
            dw = dwriteLocked();
        }
        if (fmt && dw && SUCCEEDED(dw->CreateTextLayout(s.c_str(), UINT32(s.size()), fmt, 100000.f, px * 2, &layout))) {
            DWRITE_TEXT_METRICS tm{};
            if (SUCCEEDED(layout->GetMetrics(&tm))) px_w = tm.widthIncludingTrailingWhitespace;
            layout->Release();
        }
        g_measured.emplace(key, px_w);
    }
    return px_w / w;
}

UIKIT_API BOOL uiLoadFont(const char* utf8Path) {
    if (!utf8Path || !*utf8Path) return FALSE;
    const std::wstring p = resolve(utf8Path);
    if (GetFileAttributesW(p.c_str()) == INVALID_FILE_ATTRIBUTES) {
        ukLog("loadFont: no file %s", ukShowPath(p).c_str());
        return FALSE;
    }
    std::lock_guard<std::mutex> lock(g_fontLock);
    if (std::find(g_fontFiles.begin(), g_fontFiles.end(), p) != g_fontFiles.end()) return TRUE;
    g_fontFiles.push_back(p);
    if (!rebuildFontsLocked()) {
        g_fontFiles.pop_back();
        ukLog("loadFont: could not add %s (needs Windows 10 1703 or later)", ukShowPath(p).c_str());
        return FALSE;
    }
    ukLog("loadFont: %s", ukShowPath(p).c_str());
    return TRUE;
}

// ---- window ----------------------------------------------------------------------------------------------------
UIKIT_API void uiGetOverlaySize(int* width, int* height) {
    float w, h;
    windowSize(w, h);
    if (width) *width = int(w);
    if (height) *height = int(h);
}

UIKIT_API HWND uiOverlayWindow() { return g_overlayHwnd.load(); }
