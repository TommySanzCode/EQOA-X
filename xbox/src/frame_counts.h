#pragma once
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
typedef struct {
    uint32_t reads,read_bytes,read_ms,gpu_wait_ms,errors;
    // Subsets of the sky/start phase, separate from video_wait().
    uint32_t vblank_ms,command_ms;
} FrameCounts;
extern FrameCounts frame_counts;
unsigned scene_time_ms(void);
#ifdef __cplusplus
}
#endif
