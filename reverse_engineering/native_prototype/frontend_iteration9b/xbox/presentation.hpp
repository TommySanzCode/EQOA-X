#pragma once
#include <cstdint>

namespace eqoa_runtime_xbox {
enum class PresentationResult {
    Ok, AlreadyOpen, NotOpen, InvalidArgument, ModeFailed, PbkitFailed,
    GeometryMismatch, UnsafeBackBuffer, Timeout, Faulted
};
struct PresentationStatus {
    bool open = false;
    bool faulted = false;
    std::uint32_t completed_frames = 0;
    std::uint32_t last_scanout_address = 0;
    std::uint32_t last_copy_ms = 0;
    std::uint32_t last_wait_ms = 0;
    std::uint32_t last_total_ms = 0;
};
PresentationResult presentation_open();
// Synchronous, one submitted frame at a time. Timeout is Xbox scheduling policy.
// Content remains640x448, centered vertically in640x480. No scaling or blending.
PresentationResult presentation_submit(const std::uint32_t* pixels, unsigned stride,
                                       std::uint32_t timeout_ms);
PresentationStatus presentation_status();
void presentation_close();
const char* presentation_result_name(PresentationResult);
}
