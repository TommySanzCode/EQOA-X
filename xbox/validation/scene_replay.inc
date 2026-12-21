// Private emulator replay. Isolate scenery and actor costs by holding
// camera, lighting and simulation time fixed. X cycles views, Y plays poses.
#include "field_capture.hpp"
#include "recorded_views.hpp"
static SceneSample shot;
static_assert(sizeof shot==sizeof recorded_views[0],"stale recording layout");
static void compare_scene(RwlPad pad,unsigned now){
    static unsigned selected=0,start=0,control=0,fog_control=0;
    static bool loaded=false,run=false,omit_shadows=false;
    g.tick=now;
    input(pad);
    if(hit(X)){selected=(selected+1)%(sizeof recorded_views/sizeof recorded_views[0]);loaded=false;control=0;}
    if(hit(A))control=1; // Same camera with its player forcibly shown.
    if(hit(B))control=2; // Omit only the player.
    if(hit(PAD_UP))control=0;
    if(hit(PAD_DOWN))omit_shadows=!omit_shadows;
    if(hit(PAD_LEFT))fog_control=(fog_control+1)%6;
    if(hit(Y)){run=!run;loaded=false;}
    if(!loaded){
        memcpy(&shot,recorded_views[selected],sizeof shot);
        view=shot.camera;
        loaded=media_open_world(shot.world,view.walker);
        if(!loaded){frontiers_stage[6]=99;return;}
        camera_range(&view,shot.world);
        actors_clear();g.body={};
        start=now;
    }
    scene_phase(0);
    unsigned tick=shot.tick+(run?now-start:0);
    unsigned clear=sky_prepare(&view,shot.world,shot.tick,shot.weather.hour,0,nullptr);
    lighting=shot.weather;
    // Old samples can contain additional point emitters. The first light
    // is the player's only when it is actually anchored above the player.
    const float *lamp=lighting.point[0].pos;
    lighting.lights=lighting.lights&&lamp[0]==view.walker[0]&&lamp[1]==view.walker[1]+3&&lamp[2]==view.walker[2];
    // Step duration was captured from a *moving* view. Reapplying it to
    // each still frame advances the stars even though the clock is frozen.
    if(!run)lighting.seconds=0;
    scene_phase(1);
    scene_phase(2);
    video_begin(&view,tick,clear);
    actors_begin(tick,view.camera_origin,view.combined);
    effects_begin();volumes_begin();
#ifdef CAMERA_RELATIVE_SKY
    draw_background(&view,1);
#else
    sky_draw(&view);
    night_draw(&view);
#endif
    scene_phase(3);
    // The test controls must not change the projection or draw list.
    const float limit=fminf(view.far_value,lighting.far_z);
    if(fog_control){
        if(fog_control<3){lighting.near_z=-1;lighting.far_z=0;}
        if(fog_control==5){lighting.near_z=2000;lighting.far_z=2001;}
        const float v=fog_control&1?1.f:0.f;
        lighting.fog[0]=v;lighting.fog[1]=v*.25f;lighting.fog[2]=v*.75f;
    }
    media_render(view.camera_origin,view.combined,limit);
    scene_phase(4);
    for(unsigned i=0;i<shot.count;i++){
        StandIn &f=shot.figures[i];
        f.body.details=f.dressed?&f.details:nullptr;
        bool show=true;
        if(f.body.local){
            show=g.body.update(2,false,false,f.body.pos,view.camera_origin);
            if(control)show=control==1;
        }
        if(show)actors_submit(&f.body);else actors_pose(&f.body);
    }
    scene_phase(5);
    if(!omit_shadows)actors_shadows();
    scene_phase(6);
    unsigned stride;
    video_overlay(&stride);
    scene_phase(7);
    scene_phase(8);
    video_end();
    frontiers_stage[6]=20+selected+8*control+(run?32:0)+(omit_shadows?64:0)+128*fog_control;
    scene_phase(9);
}
