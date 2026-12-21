#pragma once
#include <stdint.h>

// Single producer, single outstanding buffer. Main submits the target
// before pb_finished. The vblank handler records the retired flip before
// releasing the producer. Both interrupt paths use the same target.
struct frontiers_flip_state {
    uint32_t target;
    uint32_t pending;
    uint32_t retired;
};
#ifdef __cplusplus
extern "C" {
#endif
extern volatile struct frontiers_flip_state frontiers_flip;
#ifdef __cplusplus
}
#endif
static inline int frontiers_due(uint32_t blank, uint32_t target) {
    return (uint32_t)(blank-target)<0x80000000u;
}
static inline int frontiers_allow(uint32_t blank) {
    return !frontiers_flip.pending || frontiers_due(blank,frontiers_flip.target);
}
