// World outfits (Wardrobe Studio, Immersive version): work spread over frames. All rights reserved.
// The spawn, clothing and task code follows Kerosene (MIT License, Copyright (c) 2026 ACDevkit and the Kerosene contributors; see LICENSE-KEROSENE.txt).
#include "shared.h"

namespace jobs {
namespace {
struct Job {
    std::string label;
    std::function<void()> fn;
};
std::vector<Job> g_queue;
std::string g_current;
}

bool post(const char* label, std::function<void()> fn) {
    if (g_queue.size() >= 32) {
        util::notify("Busy: %s is still running", g_current.empty() ? "a job" : g_current.c_str());
        return false;
    }
    g_queue.push_back({label ? label : "job", std::move(fn)});
    return true;
}

size_t queued() { return g_queue.size(); }
bool busy() { return !g_current.empty() || !g_queue.empty(); }
const char* current() { return g_current.c_str(); }

void workerMain() {
    // One worker per copy of Kerosene: a second start of this fiber (a host that runs a script twice) does nothing,
    // or every job would run twice.
    static bool started = false;
    if (started) {
        util::log("worker script started a second time in this copy: the second one stops");
        return;
    }
    started = true;
    for (;;) {
        if (!g_queue.empty()) {
            Job job = std::move(g_queue.front());
            g_queue.erase(g_queue.begin());
            g_current = job.label;
            job.fn();
            g_current.clear();
        }
        WAIT(0);
    }
}

}
