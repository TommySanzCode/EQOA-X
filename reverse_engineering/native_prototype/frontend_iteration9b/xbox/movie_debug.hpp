#pragma once
#include "movie_player.hpp"
#include <windows.h>
#include <cstdio>

namespace eqoa_runtime_xbox {
// The application CRT supports C99 long-long formatting. Do not pass those
// conversions to the original Xbox kernel formatter: a different vararg width
// can turn a later %s into an invalid pointer inside the kernel debugger.
inline void movie_debug_report(const MovieReport& report)
{
    char message[512]{};
    const int written = std::snprintf(message, sizeof message,
        "FRT7 movie result=%d frames=%lu visible=%lu PCM=%llu started=%d decode_max=%lu stage_max=%lu cycle_max=%lu cycle_sum=%llu ms: %.160s\n",
        int(report.end), static_cast<unsigned long>(report.frames),
        static_cast<unsigned long>(report.visible_frames),
        static_cast<unsigned long long>(report.audio_frames), report.audio_started ? 1 : 0,
        static_cast<unsigned long>(report.max_decode_ms),
        static_cast<unsigned long>(report.max_stage_ms),
        static_cast<unsigned long>(report.max_cycle_ms),
        static_cast<unsigned long long>(report.total_cycle_ms),
        report.detail ? report.detail : "(null)");
    message[sizeof message - 1] = '\0';
    if (written < 0) {
        DbgPrint("%s", "FRT7 movie diagnostic formatting failed\n");
        return;
    }
    DbgPrint("%s", message);
}
}
