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
    float clip_z; // Optional scenery limit in camera depth. Reset by sky_prepare.
    float horizon[16];
    float haze; // Opacity of the horizon band during range contraction.
} SceneWeather;
extern SceneWeather lighting;
void media_horizon(const float *eye,float range);
// Interpolate the two neighbouring azimuth samples in world space.
// Both the stars and original sky mesh use the same angular coordinate.
static inline float sky_horizon(float x,float z,float floor){
    const float ax=x<0?-x:x,az=z<0?-z:z;
    if(!(ax+az>.0001f))return floor;
    const float t=4.f*az/(ax+az);
    float k=x>=0?(z>=0?t:16.f-t):(z>=0?8.f-t:8.f+t);
    unsigned i=(unsigned)k;
    const float a=lighting.horizon[i&15],b=lighting.horizon[(i+1)&15];
    float lo=a>floor?a:floor,hi=b>floor?b:floor;
    return lo+(hi-lo)*(k-i);
}
// Blend the original dome and stars towards the clear colour near the
// horizon. This is the same colour a fully fogged solid face produces.
// Elevation is measured on the camera-relative sky, before view pitch.
static inline float sky_visibility(const float p[3]){
    if(!(lighting.haze>0&&lighting.clip_z>0))return 1;
    const float base=28.f/lighting.clip_z;
    const float yy=p[1]*p[1],rr=p[0]*p[0]+yy+p[2]*p[2];
    if(p[1]<=0||yy<=base*base*rr)return 1-lighting.haze;
    if(yy>=.85f*.85f*rr)return 1;
    const float low=sky_horizon(p[0],p[2],base);
    const float high=low>.55f?.85f:low+.30f;
    if(yy<=low*low*rr)return 1-lighting.haze;
    if(yy>=high*high*rr)return 1;
    float u=(yy-low*low*rr)/((high*high-low*low)*rr);
    return 1-lighting.haze*(1-u*u*(3-2*u));
}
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
