// Private camera and climate test. Keep the sky archive, weather and time
// anchored to the shot. Replace just the rendering camera, after sky_prepare.
static unsigned probe_sky(unsigned selected){
    static const float dirs[][3]={
        {.98917f,0,-.14673f},{.65f,.35f,.65f},{-.98f,.12f,.11f},
        {-.30f,.82f,.48f},{.125f,.94f,-.285f}
    };
    view=shot.camera;
    float eye[3]={};
#ifdef PROBE_HOURS
    // Measure the two cloud layers without additive stars, sun or moon.
    static const float hour[]={0.f,2.f,4.885493f,6.f,12.f,17.875f,22.f};
    unsigned clear=sky_prepare(&view,shot.world,shot.tick,hour[selected/2],0,nullptr);
    unsigned direction=(selected%2)?4:0;
#elif defined(PROBE_STORM)
    // Pairs use the same two directions. Use a fixed, fully overcast
    // weather byte so changing region does not animate the cloud texture.
    Regional r{};
    r.world=shot.world;r.look=1;r.near_z=16;r.far_z=200;
    float hi[3]={.42f,.47f,.50f};
    switch(selected/2){
    case 0:r.look=0;break;
    case 1:r.rain=1;break;
    case 2:r.rain=.04f;r.look=.25f;break;
    case 3:r.snow=.5f;r.sky=.5f;hi[0]=.72f;hi[1]=.77f;hi[2]=.81f;break;
    case 4:r.sand=1;r.sky=1;hi[0]=.65f;hi[1]=.49f;hi[2]=.29f;break;
    case 5:r.whiteout=1;r.sky=1;hi[0]=.87f;hi[1]=.90f;hi[2]=.92f;break;
    case 6:r.snow=.04f;r.sky=.04f;r.look=.25f;hi[0]=.72f;hi[1]=.77f;hi[2]=.81f;break;
    }
    memcpy(r.color,hi,12);
    unsigned clear=sky_prepare(&view,shot.world,shot.tick,12.f,3,&r);
    unsigned direction=(selected%2)?4:0;
#else
    unsigned clear=sky_prepare(&view,shot.world,shot.tick,shot.weather.hour,0,nullptr);
    lighting=shot.weather;
    unsigned direction=selected/3;
    if(selected%3)memcpy(eye,view.camera_origin,12);
    if(selected%3==2){eye[0]+=.217f;eye[1]+=.031f;eye[2]-=.283f;}
#endif
    lighting.seconds=0;
    camera_look(&view,eye,dirs[direction],0);
    return clear;
}
