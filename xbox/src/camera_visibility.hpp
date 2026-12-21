#pragma once
#include <cmath>

// Reconstructed from Frontiers 0x00411ee4..0x00412068 and VIScene's
// GetActorLocation and SetActorVisibility. The Xbox feeds its own player
// placement and server visibility bit. The camera command never changes.
namespace player_camera {
constexpr float target_height=1.68f;
struct Visibility {
    bool shown=true;
    bool inside=false;
    bool placed=false;
    float location[3]{};
    bool update(int mode,bool dead,bool hidden,const float *actor,const float *eye,
                float height=target_height,bool manual_in=false){
        inside=false;
        if(!mode||manual_in){
            if(!dead)shown=false;
        }else if(mode==2){
            // Before the scene applies the new position, the actor still
            // occupies the preceding placement. Preserve binary32 grouping.
            const float *from=placed?location:actor;
            float x=from[0]-eye[0],y=(from[1]+height)-eye[1],z=from[2]-eye[2];
            inside=sqrtf((x*x+y*y)+z*z)<0.8f;
            shown=!inside;
        }else shown=true;
        if(hidden)shown=false;
        for(unsigned i=0;i<3;++i)location[i]=actor[i];
        placed=true;
        return shown;
    }
};
}
