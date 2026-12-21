#pragma once
#include "media.h"
#include "walk_bridge.hpp"
#ifdef __cplusplus
extern "C" {
#endif
typedef struct {float pos[3],inverse,color[3];} SceneLight;
typedef struct {
    unsigned world;
    float rain,snow,sand,whiteout,wind[2],near_z,far_z,color[3],look,sky,volume,gust;
} Regional;
typedef struct {
    float ambient[3],sun[3],light_dir[3],fog[3],near_z,far_z;
    float rain,snow,stars,lava,storm,seconds,hour,flash,thunder;
    float sand,whiteout,wind[2],wind_volume,roof;
    unsigned patches;
    unsigned tint,profile,submerged;
    int music,lights;
    SceneLight point[8];
} SceneWeather;
extern SceneWeather lighting;
extern int sky_gradient;
void sky_vertex_tint(const float position[3],float color[3]);
unsigned sky_prepare(const RwlFrame *view,unsigned world,unsigned ticks,float hour,unsigned weather,const Regional *regional);
#define CAMERA_RELATIVE_SKY 1
void draw_background(const RwlFrame *view,int night);
void sky_draw(const RwlFrame *view);
void media_render_water(void);
void night_draw(const RwlFrame *view);
void weather_draw(const RwlFrame *view,unsigned world);
int weather_sheltered(const float *at,unsigned world);
int sky_pass(unsigned sprite,const Surface *base,Surface *dest,int overlay);
int sky_more(unsigned sprite,const Surface *base);
const Surface *sky_texture(unsigned index);
const Surface *sky_shadow(void);
float sky_distance(unsigned world,const float *eye);
#ifdef __cplusplus
}
#endif
