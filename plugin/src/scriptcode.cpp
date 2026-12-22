// Wardrobe Studio: small changes to the game's loaded script code (scriptcode.h). All rights reserved.
#include "scriptcode.h"

#include "nativeshop.h"

#include <cstring>

namespace scriptcode {
namespace {
bool copy(void* to, const void* from, size_t n) {
    __try { memcpy(to, from, n); return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
uint64_t codeAt(uint64_t program, uint32_t offset, size_t size, uint32_t wanted) {
    uint32_t name = 0, codeSize = 0;
    uint64_t code = 0;
    if (!program || !copy(&name, reinterpret_cast<void*>(program + 0x10), 4) || name != wanted) return 0;
    if (!copy(&code, reinterpret_cast<void*>(program + 0xE8), 8) || !copy(&codeSize, reinterpret_cast<void*>(program + 0xF8), 4)) return 0;
    return code && uint64_t(offset) + size <= codeSize ? code + offset : 0;
}
bool holds(uint64_t at, const uint8_t* bytes, size_t n) {
    uint8_t is[kMost];
    return at && copy(is, reinterpret_cast<void*>(at), n) && memcmp(is, bytes, n) == 0;
}
bool write(uint64_t at, const uint8_t* bytes, size_t n) {
    MEMORY_BASIC_INFORMATION region{};
    auto* to = reinterpret_cast<uint8_t*>(at);
    if (!VirtualQuery(to, &region, sizeof region) || region.State != MEM_COMMIT) return false;
    const bool open = (region.Protect & (PAGE_READWRITE | PAGE_EXECUTE_READWRITE)) != 0;
    DWORD old = 0, ignored = 0;
    if (!open && !VirtualProtect(to, n, PAGE_READWRITE, &old)) return false;
    bool ok = true;
    if (n == 2 && (at & 1) == 0) {
        uint16_t v;
        memcpy(&v, bytes, 2);
        __try { InterlockedExchange16(reinterpret_cast<volatile SHORT*>(at), SHORT(v)); } __except (EXCEPTION_EXECUTE_HANDLER) { ok = false; }
    } else if (n == 4 && (at & 3) == 0) {
        uint32_t v;
        memcpy(&v, bytes, 4);
        __try { InterlockedExchange(reinterpret_cast<volatile LONG*>(at), LONG(v)); } __except (EXCEPTION_EXECUTE_HANDLER) { ok = false; }
    } else if (n == 8 && (at & 7) == 0) {
        LONG64 v;
        memcpy(&v, bytes, 8);
        __try { InterlockedExchange64(reinterpret_cast<volatile LONG64*>(at), v); } __except (EXCEPTION_EXECUTE_HANDLER) { ok = false; }
    } else {
        ok = copy(to, bytes, n);
    }
    if (!open) VirtualProtect(to, n, old, &ignored);
    return ok && holds(at, bytes, n);
}
uint64_t keptOr(uint64_t& found, uint32_t name) {
    if (!codeAt(found, 0, 4, name)) found = nativeshop::programOf(name);
    return codeAt(found, 0, 4, name) ? found : 0;
}
}

uint64_t shared() {

    static uint64_t found = 0;
    return keptOr(found, kShared);
}

uint64_t gamemodes() {
    static uint64_t found = 0;
    return keptOr(found, kGamemodes);
}

bool isGame(uint64_t program, const Patch& p) { return holds(codeAt(program, p.offset, p.size, p.name), p.game, p.size); }

bool put(uint64_t program, Patch& p, const uint8_t* bytes) {
    const uint64_t at = codeAt(program, p.offset, p.size, p.name);
    if (!at) return false;
    if (!holds(at, p.game, p.size) && !(p.on && holds(at, p.ours, p.size))) return false;
    memcpy(p.ours, bytes, p.size);
    p.on = true;
    return write(at, bytes, p.size);
}

bool restore(uint64_t program, Patch& p) {
    const uint64_t at = codeAt(program, p.offset, p.size, p.name);
    if (!at) { p.on = false; return false; }
    if (holds(at, p.game, p.size)) { p.on = false; return true; }
    if (!p.on || !write(at, p.game, p.size)) return false;
    p.on = false;
    return true;
}

bool restoreOurs(uint64_t program, Patch& p) {
    const uint64_t at = codeAt(program, p.offset, p.size, p.name);
    if (at && !holds(at, p.game, p.size) && !holds(at, p.ours, p.size)) return false;
    return restore(program, p);
}
}
