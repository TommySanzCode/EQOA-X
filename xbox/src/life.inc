// VIClient Msg005E, DeathCamera and the next world dump. Camera easing
// follows the pinned community implementation, using native Xbox floats.
struct Death {
    unsigned at,life;
    float pos[3],pitch,distance,yaw,time,fade;
    bool active;
} death;
void update_life(){
    if(s.dead&&(!death.active||death.life!=s.life)){
        sound_cue("death",.4f,0);
        death={};death.active=true;death.at=g.tick;death.life=s.life;
        g.attack=0;g.target=g.inspect_id=none;select_state(&s,none,0);g.invitation_seen=s.invitations;
        // A resurrection offer can arrive in the same network poll as death.
        if(l.page!=Page::dialog||s.dialog_seq==s.death_dialog)root(Page::play);
        g.pressed=0;g.following=none;g.autorun=false;
        memcpy(death.pos,view.camera_origin,12);
        float delta[3];for(unsigned j=0;j<3;j++)delta[j]=view.walker[j]-death.pos[j];
        death.distance=sqrtf(delta[0]*delta[0]+delta[2]*delta[2]);
        death.yaw=-atan2f(view.camera_direction[2],view.camera_direction[0]);
        death.pitch=view.camera_direction[1];
        if(g.first_person||death.distance<.1f){
            death.distance=4;death.pos[1]=view.walker[1]+2.2f;
            death.yaw=view.walker_heading-1.5707963f;death.pitch=-.25f;
        }
    }
    if(!s.dead&&death.active){
        sound_cue("respawn",.4f,0);
        death.active=false;death.at=g.tick;death.fade=1;
    }
}
void death_camera(){
    float dt=(g.tick-death.at)*.001f;
    if(dt>.1f)dt=1.f/30;
    death.at=g.tick;
    if(!death.active){death.fade=fmaxf(0,death.fade-dt);return;}
    const float t=death.time,d=death.distance+t*.15f,k=fminf(1,t*.25f);
    const float *body=view.walker;
    float eye[]={body[0]-cosf(death.yaw)*d,death.pos[1],body[2]+sinf(death.yaw)*d};
    death.pos[1]+=k*.019f*(dt*30);death.yaw+=k*.014f*(dt*30);
    float dir[3];float len=0;
    for(int i=0;i<3;i++){dir[i]=body[i]-eye[i];len+=dir[i]*dir[i];}
    if(len>1e-8f)for(auto &f:dir)f/=sqrtf(len);
    if(t<4){
        float mix=.5f-.5f*cosf(k*3.14159265f);
        dir[1]=death.pitch+(dir[1]-death.pitch)*mix;
        float h=dir[0]*dir[0]+dir[2]*dir[2];
        if(h>1e-10f){
            float m=sqrtf(fmaxf(0,1-dir[1]*dir[1])/h);
            dir[0]*=m;dir[2]*=m;
        }
    }else death.fade=fminf(1,death.fade+dt*.25f);
    death.time+=dt;
    camera_look(&view,eye,dir,0);
}
#include "fade.hpp"
void life_overlay(Canvas &c){
    if(death.fade>=1)c.box(0,0,640,480,0xff000000);
    else if(death.fade>0){
        unsigned light=unsigned((1-death.fade)*256);
        for(unsigned y=0;y<480;y++){
            auto *p=c.pixels+y*c.pitch;
            for(unsigned x=0;x<640;++x)p[x]=attenuate_scene(p[x],light);
        }
    }
    if(death.active&&death.fade>=.95f&&l.page==Page::play)c.center(356,"Waiting for the world...",sand);
}
unsigned cooldown(unsigned id,unsigned *total=nullptr){
    for(auto &a:s.recast)if(a.id==id&&g.tick-a.at<a.duration){
        if(total)*total=a.duration;
        return a.duration-(g.tick-a.at);
    }
    return 0;
}
// Zero-duration packets also carry ordinary weapon visuals on this host.
// They are not reliable cast-interrupt messages.
const Cast *active_cast(){
    const auto &fx=s.local_cast;
    return !s.dead&&fx.src==s.player.who.id&&journal_ticks(g.tick-fx.when)<fx.duration?&fx:nullptr;
}
bool cast_skill(const Skill &a){
    if(a.slot<0||a.slot>=10){hint("Memorize this ability first.");return false;}
    // VIWndGame 0x8060000 invokes Send0032 even on a shaded slot.
    // Manual input goes to the authoritative world. Optional profiles
    // independently filter power, range, active casts and recovery.
    if(s.extras&(1u<<23))return command(CAST,a.id,s.select_nonce);
    if(unsigned left=cooldown(a.id)){
        char line[96];snprintf(line,sizeof line,"%s recovers in %u s.",a.name,1+(left-1)/1000);
        hint(line);return false;
    }
    if(s.retail_caps&&active_cast()){hint("Already casting.");return false;}
    return command(CAST,a.id,s.retail_caps?s.select_nonce:0);
}
void cooldown_icon(Canvas &c,unsigned id,int x,int y){
    unsigned total=0,left=cooldown(id,&total);if(!left)return;
    unsigned sec=(left+999)/1000;char text[20];
    if(sec>5400)snprintf(text,sizeof text,"%uh",(sec+3599)/3600);
    else if(sec>90)snprintf(text,sizeof text,"%um",(sec+59)/60);
    else snprintf(text,sizeof text,"%u",sec);
    int cover=int((32ull*left+total-1)/total);
    for(int j=0;j<cover;j++)for(int i=0;i<32;i++)c.blend(x+i,y+j,0x00041120,159);
    c.center(y+8,text,0xff000000,x+17);c.center(y+7,text,ivory,x+16);
}
