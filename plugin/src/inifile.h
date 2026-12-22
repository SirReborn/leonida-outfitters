// Wardrobe Studio: a whole-number setting in WardrobeStudio.ini. All rights reserved.
// A key that is not in the file yet is written with its default and one line above it that says what it does. Nothing that stands in the
// file is ever changed, so a player's own values and the keys of an older version stay as they are.
#pragma once
#include <windows.h>

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <string>

namespace inifile {

inline std::string explained(const std::string& text, const std::string& section, const std::string& key, const std::string& about) {
    const auto same = [](std::string a, const std::string& b) {
        while (!a.empty() && (a.back() == ' ' || a.back() == '\t' || a.back() == '\r')) a.pop_back();
        a.erase(0, a.find_first_not_of(" \t") == std::string::npos ? a.size() : a.find_first_not_of(" \t"));
        return a.size() == b.size() && _stricmp(a.c_str(), b.c_str()) == 0;
    };
    bool here = false;
    for (size_t at = 0; at < text.size();) {
        const size_t end = std::min(text.find('\n', at), text.size());
        const std::string line = text.substr(at, end - at);
        const size_t first = line.find_first_not_of(" \t");
        if (first != std::string::npos && line[first] == '[') {
            if (here) break;
            here = same(line, "[" + section + "]");
        } else if (here && first != std::string::npos && line[first] != ';' && same(line.substr(0, line.find('=')), key)) {
            return text.substr(0, at) + "; " + about + "\r\n" + text.substr(at);
        }
        at = end + 1;
    }
    return text;
}
inline std::string narrow(const wchar_t* w) {
    std::string s;
    for (; *w; ++w) s += char(*w);
    return s;
}
inline void explain(const std::wstring& file, const wchar_t* section, const wchar_t* key, const char* about) {
    WritePrivateProfileStringW(nullptr, nullptr, nullptr, file.c_str());
    std::string text;
    FILE* f = _wfopen(file.c_str(), L"rb");
    if (!f) return;
    char part[4096];
    for (size_t n; (n = fread(part, 1, sizeof part, f)) != 0;) text.append(part, n);
    const bool read = !ferror(f);
    fclose(f);
    if (!read || (text.size() > 1 && (text[0] == '\xFF' || text[0] == '\xFE'))) return;
    const std::string with = explained(text, narrow(section), narrow(key), about);
    if (with.size() == text.size()) return;
    const std::wstring fresh = file + L".new";
    f = _wfopen(fresh.c_str(), L"wb");
    if (!f) return;
    const bool all = fwrite(with.data(), 1, with.size(), f) == with.size();
    const bool closed = fclose(f) == 0;
    if (!all || !closed || !MoveFileExW(fresh.c_str(), file.c_str(), MOVEFILE_REPLACE_EXISTING)) DeleteFileW(fresh.c_str());
}
inline int number(const std::wstring& file, const wchar_t* section, const wchar_t* key, int preset, const char* about) {
    wchar_t value[32] = {};
    GetPrivateProfileStringW(section, key, L"", value, 32, file.c_str());
    if (value[0]) return _wtoi(value);
    if (WritePrivateProfileStringW(section, key, std::to_wstring(preset).c_str(), file.c_str())) explain(file, section, key, about);
    return preset;
}
}
