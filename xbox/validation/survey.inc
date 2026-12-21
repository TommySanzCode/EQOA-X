// Private offline fixture, excluded from player executables. Four compass
// directions per zone. Each direction has a load frame and a warm frame.
// Read back the first frame separately from the timings of the second.
#include <windows.h>
#include "sweep_views.hpp"
extern "C" unsigned screen_check(unsigned *variation);
extern "C" unsigned survey_failures[3];
enum { headings=4, sweep_count=sizeof sweep_views/sizeof sweep_views[0]*headings };
struct SweepRow {
    unsigned world,zone,heading,actual,room,hash,variation,free_kib;
    unsigned load_ms,load_textures,load_bytes,load_world,load_vertices;
    unsigned warm_ms,warm_textures,warm_world,warm_vertices,models,triangles,calls;
    unsigned read_errors,texture_errors,mesh_errors;
#ifdef CHECK_VISIBILITY
    unsigned reference_models,warm_hash;
#endif
};
#ifdef CHECK_VISIBILITY
static_assert(sizeof(SweepRow)==100,"update visibility decoder");
extern "C" { unsigned reference_visibility; }
#else
static_assert(sizeof(SweepRow)==92,"update survey decoder");
#endif
extern "C" {
    struct {
        unsigned signature,count,stride;
        volatile unsigned done;
        SweepRow rows[sweep_count];
    } zone_survey={0x31535658,sweep_count,sizeof(SweepRow),0,{}};
}
static void survey_frame(unsigned now){
    static unsigned pass=0;
    const float dir[][3]={{1,-.23f,0},{0,-.23f,1},{-1,-.23f,0},{0,-.23f,-1}};
    unsigned k=zone_survey.done;
    if(k==sweep_count){frontiers_stage[6]=7777;Sleep(25);return;}
    auto &record=zone_survey.rows[k];
    auto &p=sweep_views[k/headings];
    if(!pass){
        record.world=p.world;record.zone=p.zone;record.heading=k%headings;
        record.actual=record.room=0xffffffff;
        survey_failures[0]=survey_failures[1]=survey_failures[2]=0;
        view={};
        if(!media_open_world(p.world,p.eye)){
            zone_survey.done=k+1;
            return;
        }
        int zone=-1;
        record.room=media_room(p.eye,&zone,nullptr);
        record.actual=zone;
        camera_look(&view,p.eye,dir[record.heading],0);
        memcpy(view.walker,p.eye,12);
        camera_range(&view,p.world);
        actors_clear();
    }
    g.tick=12345;
    scene_phase(0);scene_phase(1);scene_phase(2);
    unsigned clear=sky_prepare(&view,p.world,g.tick,12,0,nullptr);
    video_begin(&view,g.tick,clear);
    actors_begin(g.tick,view.camera_origin,view.combined);
    effects_begin();volumes_begin();
#ifdef CAMERA_RELATIVE_SKY
    draw_background(&view,0);
#else
    sky_draw(&view);
#endif
    scene_phase(3);
    unsigned models=scene_stats[15];
#ifdef CHECK_VISIBILITY
    reference_visibility=!pass;
#endif
    media_render(view.camera_origin,view.combined,fminf(view.far_value,lighting.far_z));
    models=scene_stats[15]-models;
    scene_phase(4);scene_phase(5);scene_phase(6);
    unsigned stride;
    video_overlay(&stride);
    scene_phase(7);scene_phase(8);
    if(!pass){
        record.load_ms=GetTickCount()-now;
        record.load_world=scene_stats[4];record.load_vertices=scene_stats[16];
        record.load_textures=scene_stats[10];record.load_bytes=scene_stats[11];
        record.hash=screen_check(&record.variation);
        record.free_kib=free_kib();
    }
#ifdef CHECK_VISIBILITY
    // First submit every candidate without the placement cache or masks.
    // Then compare the warm production image under the same camera and sun.
    if(!pass)record.reference_models=models;
    else{unsigned different;record.warm_hash=screen_check(&different);}
#endif
    video_end();scene_phase(9);
    survey_failures[0]+=frame_counts.errors;
    frontiers_stage[6]=10000+k;
    if(!pass){pass=1;return;}
    record.warm_ms=GetTickCount()-now;
    record.warm_world=scene_stats[4];record.warm_vertices=scene_stats[16];
    record.warm_textures=scene_stats[10];record.models=models;
    record.triangles=scene_stats[13];record.calls=scene_stats[12];
    record.read_errors=survey_failures[0];record.texture_errors=survey_failures[1];
    record.mesh_errors=survey_failures[2];
    __asm__ __volatile__("":::"memory");
    zone_survey.done=k+1;
    pass=0;
}
