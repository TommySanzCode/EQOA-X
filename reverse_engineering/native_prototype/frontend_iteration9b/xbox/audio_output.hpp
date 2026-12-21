#pragma once
#include <cstdint>
#include "audio_backend_mode.h"

namespace eqoa_runtime_xbox {

// Transport only: already mixed, interleaved signed 16-bit little-endian stereo.
// One producer thread owns this API. SDL consumes its copied queue separately.
enum class AudioResult {
    Ok, AlreadyOpen, NotOpen, InvalidArgument, QueueFull,
    InitializationFailed, OpenFailed, FormatMismatch, QueueFailed,
    CompletionUnavailable, FenceTimeout, DeviceFaulted
};
struct AudioStatus {
    bool open = false;
    bool paused = true;
    std::uint32_t software_queued_frames = 0;
    std::uint32_t queue_capacity_frames = 0;
    std::uint64_t submitted_frames = 0;
    bool physical_open = false;
    bool faulted = false;
    bool silence_fenced = false;
    std::uint32_t hardware_completions = 0;
    std::uint32_t fence_completions = 0;
    std::uint32_t fence_elapsed_ms = 0;
    std::uint32_t fence_analog_descriptors = 0;
    std::uint32_t fence_digital_descriptors = 0;
    std::uint32_t enabled_outputs = EQOA_AUDIO_OUTPUT_MASK;
    AudioResult fence_result = AudioResult::Ok;
};
constexpr std::uint32_t audio_rate = 48000;
constexpr std::uint32_t audio_channels = 2;
constexpr std::uint32_t audio_backend_frames = 1024;

// Starts logically paused. One physical SDL device is retained until process
// exit; subsequent opens change only the caller's logical queue capacity.
AudioResult audio_output_open(std::uint32_t queue_capacity_frames);
AudioResult audio_output_queue(const std::int16_t* stereo, std::uint32_t frames);
AudioResult audio_output_pause(bool paused);
// Clears software queue only; previously handed-off hardware samples may remain.
AudioResult audio_output_clear();
AudioStatus audio_output_status();
// Logical close: pause, clear software PCM and observe4 subsequent callbacks
// plus >=3 current-descriptor advances on EACH enabled output before reuse.
// Output mask 1 is analog stereo; mask 3 also enables S/PDIF. Disabled output
// counters stay real (normally zero); they are never synthesized as completed.
// No SDL close/join/XAudio reinitialization.
// Timeout quarantines the retained device; reopening a faulted device fails.
// Successful repeats are idempotent; no physical device is also benign.
AudioResult audio_output_close(std::uint32_t timeout_ms = 500);
const char* audio_result_name(AudioResult result);

} // namespace eqoa_runtime_xbox
