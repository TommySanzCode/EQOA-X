// Frontiers CLIENT and SUPPORT. Coordinates here are in the original
// 640 x 448 drawing space. The Xbox presentation supplies the 16 line offset.
#pragma once
#include <math.h>
namespace field_hud {
// Optional FIELD_RULES bits. Older listeners never set these and retain
// the original Start-on-press behaviour.
constexpr unsigned map_shortcut=1u<<31,map_locked=1u<<30;
constexpr unsigned rotation_locked=1u<<28,quick_gems=1u<<27;
struct StartKey {
    enum Action { idle, waiting, menu, atlas };
    bool pending=false;
    unsigned since=0;
    Action step(unsigned now,bool pressed,bool held,unsigned flags){
        if(!(flags&map_shortcut)||(flags&map_locked)){
            pending=false;
            return pressed?menu:idle;
        }
        if(pressed){pending=true;since=now;}
        if(!pending)return idle;
        bool long_press=now-since>=500;
        if(held&&!long_press)return waiting;
        pending=false;
        return long_press?atlas:menu;
    }
};

// Same orientation as Rose and the party dots. The aim vector is from
// the player (not the third-person camera) and has no party distance cap.
inline bool waypoint(float dx,float dz,const float *forward,float radius,int &x,int &y){
    float fx=forward[0],fz=forward[2];
    float norm=(fx*fx+fz*fz)*(dx*dx+dz*dz);
    if(!(norm>1e-8f))return false;
    float k=radius/sqrtf(norm);
    x=39+(int)roundf((fx*dz-fz*dx)*k);
    y=54-(int)roundf((fx*dx+fz*dz)*k);
    return true;
}

inline float fraction(int n,int maximum){
    if(n<=0||maximum<=0)return 0;
    return n>=maximum?1.0f:float(n)/float(maximum);
}
inline float glow(float old,bool active){
    float f=old+(active?.32f:-.105f);
    return f<.3f?.3f:f>1?1:f;
}
struct State {
    float target=.3f,group=.3f,pet=.3f,list=.3f;
    bool target_on=false,group_on=false,pet_on=false;
    unsigned lit_until=0,stamp=0;
    void touch(unsigned now){lit_until=now+20000;}
    void step(unsigned now){
        target=glow(target,target_on);
        group=glow(group,group_on);
        pet=glow(pet,pet_on);
        list=glow(list,lit_until&&int(lit_until-now)>=0);
    }
};
// ExpForLevel, 00511F58, takes the level being entered.
inline unsigned needed(unsigned level){
    return level*level*level*(level>=51?((level-1)*27+20):((level-1)*28+25));
}
struct Rose {
    float sn,cs;
    int u,v;
    explicit Rose(float heading,unsigned region=0){
        const float a=heading+3.1415927f;
        sn=sinf(a);cs=cosf(a);
        u=region==2?397:region==3?442:24;
        v=region==2||region==3?441:243;
    }
    void point(float x,float y,float &sx,float &sy)const{
        sx=x*cs-y*sn+39;sy=x*sn+y*cs+54;
    }
};
// A BlitEx with a width of zero is empty. It does not request the
// texture's default width. Partial fills crop from the left.
template<class Draw> inline void gauge(Draw &d,int bar,int x,int y,bool lit,float v){
    const bool small=bar==152;
    const float a=lit?1.0f:.3f;
    d.part(small?151:136,x,y,-1,a);
    int w=(int)(d.width(bar)*v);
    d.part(bar,x+(small?3:2),y+(small?1:2),w,a);
}
// VIWndGame::OnDrawSelf, 0049C1D8, through its last player gauge.
template<class Draw> inline void player(Draw &d,unsigned hp,int power,int maximum,
                                        unsigned level,unsigned exp,float yaw,unsigned region=0){
    d.part(6,10,15);
    d.compass(Rose(yaw,region));
    gauge(d,7,69,36,true,fraction(hp,255));
    gauge(d,9,69,46,true,fraction(power,maximum));
    const unsigned need=level<=254?needed(level+1):0;
    const unsigned fifth=need/5;
    const float progress=fifth&&exp<5*fifth?float(exp%fifth)/float(fifth):0;
    gauge(d,152,69,66,true,progress);
    gauge(d,8,69,56,true,need&&exp<need?float(exp)/float(need):need?1.f:0.f);
}
template<class Draw> inline void plate(Draw &d,int end,int x,int y,int w,float alpha){
    const int cap=d.width(end);
    d.part(end,x,y,-1,alpha);
    d.part(end+1,x+cap,y,w-cap*2,alpha);
    d.part(end,x+w-cap,y,-1,alpha,1);
}
template<class Draw> inline void target(Draw &d,bool present,unsigned hp,int disposition,float alpha){
    d.tag(408,20,348,alpha);
    plate(d,25,20,373,174,alpha);
    d.target_name(107,385,alpha);
    gauge(d,7,30,398,present,fraction(hp,255));
    if(present&&disposition>=0){
        int icon=disposition<2?115:disposition>=4&&disposition<=6?117:116;
        d.part(icon,95,400,-1,alpha);
    }
}
// VIWndHUDMenu::DrawList. The selected item goes first. Five normal
// entries form a page. The client can append four temporary abilities.
template<class Draw> inline void ability_list(Draw &d,unsigned selected,unsigned count,float alpha){
    plate(d,27,430,25,162,alpha);
    d.ability_name(selected,511,35,alpha);
    d.part(30,589,13,-1,alpha);
    d.part(31,589,172+(int(count)-5)*31,-1,alpha,2);
    unsigned k=selected;
    for(unsigned i=0;i<count;i++){
        int y=21+i*31;
        d.part(29,593,y,-1,alpha);
        d.ability(k,600,y+2,alpha);
        if(++k==count)k=0;
    }
}
inline bool marker(float yaw,const float *eye,const float *pos,float &x,float &y){
    const float dx=pos[0]-eye[0],dy=pos[1]-eye[1],dz=pos[2]-eye[2];
    if(sqrtf(dx*dx+dy*dy+dz*dz)>2000)return false;
    float a=atan2f(dx,dz)-yaw;
    if(a>3.1415927f)a-=6.2831855f;
    if(a<-3.1415927f)a+=6.2831855f;
    x=39-sinf(a)*27;
    y=55-cosf(a)*27;
    return true;
}
}
