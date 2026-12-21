#pragma once
#include "actors.h"
#include "eqoa_playback.h"
#include <cmath>

// VIWalkControl::UpdateSprite -> VIHSprite::BlendToCenterTransform.
// Only vertical translation and rotation about local X are requested here.
struct PlayerPose {
    struct Key {
        float center;
        EqoaPose frame;
    };
    unsigned model,started;
    Key from,to;

    void apply(Creature &body,unsigned now,unsigned flags,float pitch,float height,float scale){
        constexpr unsigned duration=400;
        if(model!=body.model){
            model=body.model;
            to={0,{{0,0,0,1,1,0,0,0}}};
            started=now-duration-1;
        }
        // The original ignores new requests through the end of the blend,
        // including the exact endpoint. Restarting every frame never settles.
        if(now-started>duration){
            started=now;
            from=to;
            const bool surface=(flags&0x10a8)!=0;
            const float half=(flags&0x854)&&!surface?pitch*.5f:0.f;
            const float y=height*scale;
            to={y,{{sinf(half),0,0,cosf(half),1,0,surface?height-y:0.f,0}}};
        }
        body.pitch=0;
        if(!from.frame.value[0]&&!to.frame.value[0]&&!from.frame.value[6]&&!to.frame.value[6])return;
        const float t=float(now-started)/duration;
        const float center=from.center+(to.center-from.center)*t;
        EqoaPose pose;
        eqoa_interpolate(&pose,&from.frame,&to.frame,t);
        body.pos[1]+=pose.value[6];
        if(!pose.value[0])return;
        // Fold S * T(-center) * pitch * T(center) into the regular actor
        // transform. Geometry, attachments and particle anchors share it.
        body.pitch=2.f*atan2f(pose.value[0],pose.value[3]);
        const float forward=-center*sinf(body.pitch);
        body.pos[0]+=forward*sinf(body.heading);
        body.pos[1]+=center*(1.f-cosf(body.pitch));
        body.pos[2]+=forward*cosf(body.heading);
    }
};
