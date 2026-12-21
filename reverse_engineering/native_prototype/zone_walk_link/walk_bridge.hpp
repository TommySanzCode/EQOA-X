/* C interface of the RWL1 walkable room bridge: sealed movement/camera update plus original view/projection words. */
#pragma once
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
enum { RWL_BUTTON_A=1, RWL_BUTTON_B=2, RWL_BUTTON_X=4, RWL_BUTTON_Y=8, RWL_BUTTON_START=16, RWL_BUTTON_BACK=32 };
typedef struct RwlPad { uint32_t valid; int16_t lx,ly,rx,ry; uint32_t buttons; } RwlPad;
typedef struct RwlFrame {
    float view[16];         /* original VICamera view matrix words +0x30..+0x6c, row vectors */
    float projection[16];   /* original VIRaster::Frustum words (+0x70) */
    float combined[16];     /* +0xf0: authored row-vector product of view and projection */
    float camera_origin[3],camera_direction[3],walker[3];
    float walker_heading,near_value,far_value;
    uint32_t frame,autopilot,autopilot_step,supported,walk_steps,camera_steps,failures;
    const char* boundary;
    uint32_t forward_byte,side_byte,orbit_byte,pitch_byte,walk_only,pad_live;
    uint32_t walk_flags;float velocity[3],force[3];uint32_t move_calls,move_failures,body_queries;
    /* Authored profiling counters for this frame (rdtsc kilocycles): the sealed update as a whole, and inside it the
       prefilter selections, the sealed sphere queries and the sweep initializations. Diagnostic only. */
    uint32_t select_calls,query_calls,init_calls,select_kcycles,query_kcycles,init_kcycles,update_kcycles;
} RwlFrame;
uint32_t rwl_initialize(void);                 /* 0 on success */
uint32_t rwl_frame(const RwlPad* pad,uint32_t now_ms,RwlFrame* out);
uintptr_t rwl_arena(void);
uint32_t rwl_arena_size(void);
const void* rwl_snapshots(void);              /* fixed table of rwl_snapshot_count() records */
uint32_t rwl_snapshot_bytes(void);            /* bytes of one record */
uint32_t rwl_snapshot_count(void);
uint32_t rwl_snapshots_done(void);
uint32_t rwl_autopilot_frames(void);          /* logical frames until the script completes */
/* Compares the culled collision provider against the full triangle array on pseudo-random sweeps; returns mismatches. */
uint32_t rwl_culling_selftest(uint32_t sweeps,uint32_t* candidate_total,uint32_t* overflow_count);
uint32_t rwl_culling_overflows(void);         /* queries that fell back to the full array so far */
#ifdef __cplusplus
}
#endif
