#pragma once
#include "launch.h"
#include "eqoa_playback.h"
#ifdef __cplusplus
extern "C" {
#endif
void sound_start(const FrontLaunch *settings);
void sound_pending(const unsigned char *data);
void sound_settings(const FrontLaunch *settings);
void sound_frame(const char *name,int loop,int combat,unsigned now);
void sound_ui(unsigned cue);
void sound_lobby(int enabled);
void sound_listener(const float *p,const float *dir,int inside,unsigned now);
void sound_pump(void);
void sound_actor(EqoaPlayer *player,const float *at,unsigned owner,unsigned continuous,float gain);
void sound_placed(unsigned owner,unsigned id,const float *pos,float size);
void sound_cue(const char *name,float volume,float pan);
void sound_effect(unsigned owner,unsigned id,const float *pos,float size,unsigned flags,int start);
void sound_stop_effect(unsigned owner);
unsigned sound_arena_probe(void);
void sound_arena_close(void);
void sound_arena_music(int active);
int sound_film_step(unsigned now,int start);
void sound_film_stop(void);
void sound_film_draw(unsigned *pixels,unsigned stride);
void sound_close(void);
#ifdef __cplusplus
}
#endif
