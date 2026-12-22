/* Native client movement and camera state. */
#pragma once
#include <stdint.h>

// The journal counts 983.04 ticks per second. Split at whole cycles so
// uint32_t wall-clock deltas (including across wrap) never overflow.
// Apply the even interrupt quantization only to the walker / camera.
static inline uint32_t journal_ticks(uint32_t ms){
    return ms/3125u*3072u + ms%3125u*3072u/3125u;
}
static inline uint32_t walker_ticks(uint32_t elapsed_ms){
    return journal_ticks(elapsed_ms)&~1u;
}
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
    float walker_heading,near_value,far_value,pitch;
    float angular[3],torque[3],floor,target_heading;
    uint32_t frame,supported,walk_steps,camera_steps,failures,locomotion,portrait;
    const char* boundary;
    uint32_t forward_byte,side_byte,orbit_byte,pitch_byte,walk_only,pad_live;
    uint32_t walk_flags;float velocity[3],force[3];uint32_t move_calls,move_failures,body_queries;
    /* Authored profiling counters for this frame (rdtsc kilocycles): the sealed update as a whole, and inside it the
       prefilter selections, the sealed sphere queries and the sweep initializations. Diagnostic only. */
    uint32_t select_calls,query_calls,init_calls,select_kcycles,query_kcycles,init_kcycles,update_kcycles;
} RwlFrame;
/* CPU-only 640x480 pixels, valid between the walk and the next movement query. */
unsigned *walker_canvas(void);
int walker_enter(unsigned world,const float *at,float heading);
/* Local animation inputs only. The server still receives the physical gait. */
typedef struct WalkerSprite { unsigned gait; float height; } WalkerSprite;
WalkerSprite walker_sprite(void);
void walker_speed(float run_speed);
void walker_ride(const float *seat);
int walker_fish_water(float *point);
void walker_style(int mode,float eye_height);
void walker_turn_rate(int mode,unsigned percent);
void walker_aim_axes(const RwlPad *pad,float *turn,float *pitch);
void walker_end_aim(float heading);
void walker_jump(unsigned race);
/* ApplyRaceCamera for the visible Start menu. A failed sweep leaves out intact. */
int walker_menu_camera(RwlFrame *out,const float *preset);
enum { WALK_AUTORUN=1,WALK_FOLLOW=2,WALK_FACE=4,WALK_LOCKED=8,WALK_CAST=16,WALK_INVERTED=32 };
unsigned walker_guide(const RwlPad *pad,unsigned mode,const float *target);
void camera_look(RwlFrame *view,const float *eye,const float *direction,int portrait);
void camera_range(RwlFrame *view,unsigned world);
uint32_t rwl_frame(const RwlPad* pad,uint32_t now_ms,RwlFrame* out);
#ifdef __cplusplus
}
#endif
