// Wardrobe Studio: the studio spots and the way back (JSON). All rights reserved.
#include "store.h"

#include <fstream>
#include <nlohmann/json.hpp>
#include <vector>

using nlohmann::json;

namespace store {
namespace {
const wchar_t* kLocations = L"wardrobe_locations.json";

const Spot kBuiltIn[] = {
    {true, 600.5334f, 3762.0569f, 3.9900f, 0.613749f, "Default", true},
};

bool isBuiltInCopy(const Spot& s) {
    for (const Spot& b : kBuiltIn) {
        if (!b.set) continue;
        const float dx = s.x - b.x, dy = s.y - b.y, dz = s.z - b.z;
        if (s.name == b.name || dx * dx + dy * dy + dz * dz < 1.f) return true;
    }
    return false;
}

std::vector<Spot> g_spots;
int g_selected = -1;
Spot g_return;
DWORD g_returnPid = 0;

std::wstring path(const wchar_t* f) { return ws::moduleDir() + f; }

json readFile(const wchar_t* f) {
    std::ifstream in(path(f), std::ios::binary);
    if (!in) return json::object();
    json j = json::parse(in, nullptr, false);
    if (j.is_discarded() || !j.is_object()) {
        ws::log("store: %ls is not valid JSON; starting it again", f);
        return json::object();
    }
    return j;
}
void writeFile(const wchar_t* f, const json& j) {
    const std::wstring tmp = path(f) + L".tmp";
    {
        std::ofstream out(tmp, std::ios::binary | std::ios::trunc);
        if (!out) { ws::log("store: can't write %ls", f); return; }
        out << j.dump(2);
    }
    MoveFileExW(tmp.c_str(), path(f).c_str(), MOVEFILE_REPLACE_EXISTING);
}

json spotJson(const Spot& s) { return {{"x", s.x}, {"y", s.y}, {"z", s.z}, {"heading", s.heading}}; }
Spot spotFrom(const json& j) {
    Spot s;
    if (!j.is_object() || !j.contains("x") || !j.contains("y") || !j.contains("z")) return s;
    s.x = j.value("x", 0.f);
    s.y = j.value("y", 0.f);
    s.z = j.value("z", 0.f);
    s.heading = j.value("heading", 0.f);
    s.set = true;
    return s;
}

void saveLocations() {
    perf::Scope perfScope(perf::kStoreSave);
    json j = json::object();
    json mine = json::array();
    for (const Spot& s : g_spots)
        if (!s.builtIn) {
            json o = spotJson(s);
            o["name"] = s.name;
            mine.push_back(o);
        }
    j["studios"] = mine;
    if (g_selected >= 0 && g_selected < int(g_spots.size())) j["selected"] = g_spots[size_t(g_selected)].name;
    if (g_return.set) {
        j["return_point"] = spotJson(g_return);
        j["return_pid"] = g_returnPid;
    }
    writeFile(kLocations, j);
}

void loadLocations() {
    const json loc = readFile(kLocations);
    g_spots.clear();
    for (const Spot& s : kBuiltIn)
        if (s.set) g_spots.push_back(s);
    if (loc.contains("studios") && loc["studios"].is_array())
        for (const json& o : loc["studios"]) {
            Spot s = spotFrom(o);
            if (!s.set) continue;
            s.name = o.value("name", std::string());
            if (s.name.empty()) s.name = ws::fmt("My studio %zu", g_spots.size() + 1);
            if (isBuiltInCopy(s)) continue;
            g_spots.push_back(s);
        }
    if (Spot old = spotFrom(loc.value("studio", json())); old.set) {
        old.name = "My studio";
        g_spots.push_back(old);
    }
    g_selected = g_spots.empty() ? -1 : 0;
    const std::string want = loc.value("selected", std::string());
    for (size_t i = 0; i < g_spots.size(); ++i)
        if (g_spots[i].name == want) g_selected = int(i);
    g_return = spotFrom(loc.value("return_point", json()));
    g_returnPid = loc.contains("return_pid") && loc["return_pid"].is_number_unsigned() ? loc["return_pid"].get<DWORD>() : 0;
}
}

void load() {
    loadLocations();
    ws::log("store: %zu studio spots (%s selected)", g_spots.size(),
            g_selected >= 0 ? g_spots[size_t(g_selected)].name.c_str() : "none");
}

Spot studio() { return g_selected >= 0 && g_selected < int(g_spots.size()) ? g_spots[size_t(g_selected)] : Spot{}; }
Spot returnPoint() { return g_return; }
void setReturnPoint(const Spot& s) {
    g_return = s;
    g_returnPid = s.set ? GetCurrentProcessId() : 0;
    saveLocations();
}
bool returnPointThisRun() { return g_return.set && g_returnPid == GetCurrentProcessId(); }
}
