#pragma once
#include "walk_bridge.hpp"
#include "launch.h"
#ifdef __cplusplus
extern "C" {
#endif
enum { PAD_UP=64, PAD_DOWN=128, PAD_LEFT=256, PAD_RIGHT=512,
       PAD_LT=1024, PAD_RT=2048, PAD_WHITE=4096, PAD_BLACK=8192,
       PAD_L3=16384, PAD_R3=32768 };
// Boot and frame counters for 64 MiB emulator diagnostics. No account data.
extern volatile unsigned frontiers_stage[26];
extern unsigned scene_stats[17];
void scene_phase(unsigned index);
static inline void boot_step(unsigned phase){frontiers_stage[1]=phase;}
int video_open(void);
unsigned free_kib(void);
unsigned video_memory_kib(void);
void video_begin(const RwlFrame *frame,unsigned now,unsigned clear);
unsigned *video_overlay(unsigned *stride,unsigned **tiles);
void video_end(void);
void pad_start(void);
void read_pad(RwlPad *pad);
void pad_vibrate(unsigned power,unsigned duration,unsigned mode);
void game_init(const FrontLaunch *launch,int loaded);
void game_loop(RwlPad pad,unsigned time);
unsigned console_minutes(void);
#ifdef __cplusplus
}
#endif
