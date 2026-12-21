#include "runner.hpp"
#include <cstdlib>
#include <hal/debug.h>
#include <hal/video.h>
#include <windows.h>

extern "C" { alignas(16) volatile uint32_t crs_observer[80]{}; }
namespace {
uint32_t* arena = nullptr;
uint32_t allocation_status = 0;
eqoa_core_diagnostic::Report report{};
}
extern "C" __declspec(noinline) void crs_publish(uint32_t phase, uint32_t failures) {
    ++crs_observer[3];
    __asm__ __volatile__("" ::: "memory");
    crs_observer[0] = 0x31535243; crs_observer[1] = 2; crs_observer[2] = 80;
    crs_observer[4] = 2; crs_observer[5] = phase; crs_observer[6] = phase == 2 ? 2 : 0;
    crs_observer[7] = failures; crs_observer[8] = phase == 2 ? eqoa_core_diagnostic::OutputWords * 4 : 0;
    crs_observer[9] = reinterpret_cast<uintptr_t>(XVideoGetFB());
    crs_observer[10] = 640; crs_observer[11] = 480; crs_observer[12] = 2560;
    for (uint32_t i = 13; i < 80; ++i) crs_observer[i] = 0;
    if (report.stage) { crs_observer[13] = 1; crs_observer[14] = report.index; crs_observer[15] = report.stage; }
    if (phase == 2) {
        crs_observer[16] = 0; crs_observer[17] = 0;
        crs_observer[18] = reinterpret_cast<uintptr_t>(arena);
        crs_observer[19] = eqoa_core_resources::TableWords * 4;
        crs_observer[20] = 1; crs_observer[21] = 0;
        crs_observer[22] = reinterpret_cast<uintptr_t>(arena + eqoa_core_resources::TableWords);
        crs_observer[23] = eqoa_core_diagnostic::Cases * 12;
    }
    crs_observer[52] = reinterpret_cast<uintptr_t>(arena);
    crs_observer[53] = arena ? eqoa_core_diagnostic::OutputWords * 4 : 0;
    crs_observer[54] = allocation_status;
    __asm__ __volatile__("" ::: "memory");
    ++crs_observer[3];
}

int main() {
    crs_publish(1, 0);
    const bool video = XVideoSetMode(640, 480, 32, REFRESH_DEFAULT) != FALSE;
    crs_publish(1, video ? 0 : 1);
    arena = static_cast<uint32_t*>(std::calloc(eqoa_core_diagnostic::OutputWords, 4));
    allocation_status = arena ? 1 : 2;
    const bool completed = arena && eqoa_core_diagnostic::run(arena, eqoa_core_diagnostic::OutputWords, report);
    if (video) {
        debugPrint("CRS1-20260913-A\nOriginal Core interface resources\n\n");
        debugPrint("Table: 16,385 words\nAngle cases: 135,428\nNative completion: %s\n\n", completed ? "YES" : "FAILED");
        debugPrint("Host checks every output byte.\nOriginal instruction reference.\nPS2 runtime and timing unverified.\n");
    }
    crs_publish(completed ? 2 : 3, (completed ? 0 : 1) + (video ? 0 : 1));
    for (;;) Sleep(1000);
}
