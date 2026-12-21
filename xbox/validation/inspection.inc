// Private stationary cameras. Use the same weather and view setup as
// survey.inc and the same controller/trace interface as scene_replay.inc.
#include <windows.h>
#include "recorded_views.hpp"
extern "C" void inspect_frame(unsigned scene);
static void compare_scene(RwlPad pad,unsigned now){
    static unsigned selected=0;
    static bool loaded=false;
    g.tick=12345;
    input(pad);
    if(hit(X)){selected=(selected+1)%(sizeof inspection/sizeof inspection[0]);loaded=false;}
    const auto &point=inspection[selected];
    if(!loaded){
        view={};
        loaded=media_open_world(point.world,point.eye);
        if(!loaded){frontiers_stage[6]=99;return;}
        camera_look(&view,point.eye,point.dir,0);
        memcpy(view.walker,point.eye,12);
        camera_range(&view,point.world);
        actors_clear();
    }
    scene_phase(0);scene_phase(1);scene_phase(2);
    unsigned clear=sky_prepare(&view,point.world,g.tick,12,0,nullptr);
    lighting.seconds=0;
    video_begin(&view,g.tick,clear);
    actors_begin(g.tick,view.camera_origin,view.combined);
    effects_begin();volumes_begin();
#ifdef CAMERA_RELATIVE_SKY
    draw_background(&view,0);
#else
    sky_draw(&view);
#endif
    scene_phase(3);
    media_render(view.camera_origin,view.combined,fminf(view.far_value,lighting.far_z));
    scene_phase(4);scene_phase(5);scene_phase(6);
    unsigned stride;
    video_overlay(&stride);
    scene_phase(7);scene_phase(8);
    inspect_frame(20+selected);
    video_end();
    frontiers_stage[6]=20+selected;
    scene_phase(9);
    // A photographed field view does not contribute to FPS comparisons.
    Sleep(25);
}
