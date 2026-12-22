#pragma once

#include <windows.h>

#include <cstdint>
#include <cstdio>
#include <cstring>

namespace overhook {
using Say = void (*)(const char* line);

struct Slot {
    uint64_t id;
    const char* name;
    uint8_t* fn = nullptr;
    uint8_t original[8] = {};
    uint8_t armed[8] = {};
    bool created = false, enabled = false;
};

inline bool g_keep = false;

inline bool jumps(const uint8_t* f) { return f[0] == 0xE9 || f[0] == 0xEB || (f[0] == 0xFF && f[1] == 0x25); }

inline const uint8_t* target(const uint8_t* f) {
    __try {
        if (f[0] == 0xE9) { int32_t d; memcpy(&d, f + 1, 4); return f + 5 + d; }
        if (f[0] == 0xEB) return f + 2 + static_cast<int8_t>(f[1]);
        if (f[0] == 0xFF && f[1] == 0x25) {
            int32_t d; memcpy(&d, f + 2, 4);
            const uint8_t* to; memcpy(&to, f + 6 + d, 8);
            return to;
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) {}
    return nullptr;
}

inline const uint8_t* follow(const uint8_t* f) {
    for (int i = 0; i < 6; ++i) {
        const uint8_t* to = target(f);
        if (!to) break;
        f = to;
    }
    return f;
}

inline bool isOurThunk(const uint8_t* f) {
    static constexpr uint8_t kHead[] = {0x53, 0x48, 0x83, 0xEC, 0x20, 0x48, 0x89, 0xCB, 0xFF, 0x15};
    __try { return memcmp(f, kHead, sizeof kHead) == 0; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}

inline void who(const uint8_t* fn, char* out, size_t n) {
    const uint8_t* to = follow(fn);
    HMODULE m = nullptr;
    char path[MAX_PATH] = {};
    if (GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                           reinterpret_cast<LPCSTR>(to), &m) && GetModuleFileNameA(m, path, MAX_PATH)) {
        const char* s = strrchr(path, '\\');
        snprintf(out, n, "%s", s ? s + 1 : path);
    } else {
        snprintf(out, n, "a mod whose file is not known (bytes %02X %02X %02X %02X %02X %02X)",
                 fn[0], fn[1], fn[2], fn[3], fn[4], fn[5]);
    }
}

inline bool works(const Slot& s) {
    return s.enabled && (memcmp(s.fn, s.armed, sizeof s.armed) == 0 || jumps(s.fn));
}

inline bool make(Slot& s, void* detour, void* tramp, bool onTop, Say say) {
    char line[320], mod[200];
    if (!s.fn || s.enabled) return false;
    if (s.created) {
        if (memcmp(s.fn, s.original, sizeof s.original) == 0) return true;
        MH_RemoveHook(s.fn);
        s.created = false;
    }
    const bool hooked = jumps(s.fn);
    if (hooked && !onTop) return false;
    if (hooked && isOurThunk(follow(s.fn))) {
        snprintf(line, sizeof line, "%s is in use by another copy of this hook just now", s.name);
        say(line);
        return false;
    }
    if (hooked) who(s.fn, mod, sizeof mod);
    memcpy(s.original, s.fn, sizeof s.original);
    void* on = nullptr;
    const MH_STATUS st = MH_CreateHook(s.fn, detour, &on);
    if (st != MH_OK) {
        snprintf(line, sizeof line, "%s not hooked (%s)%s%s", s.name, MH_StatusToString(st), hooked ? ", hooked before by " : "", hooked ? mod : "");
        say(line);
        return false;
    }
    memcpy(tramp, &on, 8);
    s.created = true;
    if (hooked) {
        snprintf(line, sizeof line, "%s was already hooked by %s: ours goes on top, both run", s.name, mod);
        say(line);
    }
    return true;
}

inline bool queue(Slot& s, bool on, Say say) {
    if (!s.created || s.enabled == on) return false;
    if (on) return memcmp(s.fn, s.original, sizeof s.original) == 0 && MH_QueueEnableHook(s.fn) == MH_OK;
    if (memcmp(s.fn, s.armed, sizeof s.armed) != 0) {
        char line[200];
        snprintf(line, sizeof line, "%s was changed by another mod while ours was on: left as it is, ours only passes calls on", s.name);
        say(line);
        return false;
    }
    return MH_QueueDisableHook(s.fn) == MH_OK;
}
inline void queued(Slot& s, bool on) {
    s.enabled = on;
    if (on) memcpy(s.armed, s.fn, sizeof s.armed);
}

inline bool covered(const Slot& s) { return s.enabled && memcmp(s.fn, s.armed, sizeof s.armed) != 0; }

inline bool passOn(const Slot& s, void* onward) {
    if (s.armed[0] != 0xE9 || !onward) return false;
    int32_t d;
    memcpy(&d, s.armed + 1, 4);
    uint8_t* relay = s.fn + 5 + d;
    static constexpr uint8_t kJump[] = {0xFF, 0x25, 0, 0, 0, 0};
    __try {
        if (memcmp(relay, kJump, sizeof kJump) != 0) return false;
        InterlockedExchange64(reinterpret_cast<volatile LONG64*>(relay + sizeof kJump), reinterpret_cast<LONG64>(onward));
        return true;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
}
