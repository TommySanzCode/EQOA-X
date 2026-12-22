#pragma once
#include <cmath>

// Player-facing target controls. Times are unsigned Xbox ticks in ms.
namespace field_target {
constexpr unsigned none=~0u;
constexpr float pi=3.14159274f;
constexpr float limit=1.5607964f;

// VIClient::CycleTarget, CLIENT 00414218. This is a *squared* distance.
inline bool reachable(float square){return square<40000.f;}
inline float priority(float square,float screen_x,bool close,bool dead){
    return (close?0.f:(sqrtf(square)/50.f)*.35f+(square<25.f?0.f:screen_x*screen_x))
        +(dead?2.f:0.f);
}

// Optional later-service ordering. Do not change eligibility or centre aim.
inline float floor_penalty(float height){
    const float h=fabsf(height);
    return h<=3.f?0.f:h>=6.f?1.5f:(h-3.f)*.5f;
}

struct Centre {
    unsigned id=none;
    float best=999999.f;
    // Projected x and y are already divided by w. Keep the first tie.
    void consider(unsigned candidate,float x,float y){
        const float d=sqrtf(x*x+y*y);
        if(d<best){id=candidate;best=d;}
    }
};

inline float clamp_pitch(float p){return p < -limit ? -limit : p > limit ? limit : p;}
inline float wrap(float h){
    if(h<0)h+=2.f*pi;
    if(h>=2.f*pi)h-=2.f*pi;
    return h;
}
inline float pitch_of(const float *d){
    return atan2f(-d[1],sqrtf(d[0]*d[0]+d[2]*d[2]));
}

// The walk camera is roll-free. Construct the yaw/pitch rotations only
// during the 0.2 s transition and interpolate on their shortest arc.
struct Rotation {
    float x,y,z,w;
    static Rotation from(float h,float p){
        const float a=sinf(.5f*h),b=cosf(.5f*h),c=sinf(.5f*p),d=cosf(.5f*p);
        return {b*c,a*d,-a*c,b*d};
    }
    void blend(const Rotation &other,float k,float *out)const{
        float dot=x*other.x+y*other.y+z*other.z+w*other.w;
        const float sign=dot<0?-1.f:1.f;
        dot*=sign;
        float from=1.f-k,to=k*sign;
        if(dot<.9995f){
            const float angle=acosf(dot),denom=sinf(angle);
            from=sinf((1.f-k)*angle)/denom;
            to=sign*sinf(k*angle)/denom;
        }
        const float a=x*from+other.x*to,b=y*from+other.y*to,
                    c=z*from+other.z*to,d=w*from+other.w*to;
        const float scale=2.f/(a*a+b*b+c*c+d*d);
        out[0]=scale*(a*c+b*d);
        out[1]=scale*(b*c-a*d);
        out[2]=1.f-scale*(a*a+b*b);
    }
};

struct Aim {
    unsigned trigger=0,pressed=0,last=0,blend_ms=0;
    bool manual=false;
    float amount=0,heading=0,pitch=0,alpha=.5f;

    bool active()const{return manual&&amount==1.f;}
    void arm(unsigned button,unsigned now){trigger=button;pressed=now;}
    void blend(unsigned ms){
        // Count elapsed time once, so an exact 200 ms transition does not
        // need one more frame due to accumulation of rounded fractions.
        blend_ms=ms;
        amount=ms/200.f;
    }
    // VIWndGame +3c/+40. A tap has already cycled the target on press.
    // Return true only on a release that requires ResetView.
    bool tick(unsigned now,unsigned held,int mode,const float *dir,float body_yaw,float body_pitch){
        const unsigned dt=now-last;
        last=now;
        if(!(trigger&held)){
            const bool released=manual;
            trigger=0;manual=false;
            if(!mode&&blend_ms)blend(0);
            else if(!released&&blend_ms)blend(dt>=blend_ms?0:blend_ms-dt);
            return released;
        }
        if(!manual&&now-pressed>300){
            manual=true;
            heading=wrap(mode==3?atan2f(dir[0],dir[2]):body_yaw);
            pitch=clamp_pitch(mode==3?pitch_of(dir):body_pitch);
            blend(mode?0:200);
        }else if(manual){
            blend(dt>=200-blend_ms?200:blend_ms+dt);
        }else if(blend_ms){
            blend(dt>=blend_ms?0:blend_ms-dt);
        }
        return false;
    }
    void steer(float horizontal,float vertical){
        // Stick values already include the Xbox-to-VIPad mapping and inversion.
        if(!active())return;
        heading=wrap(heading+horizontal*.05f);
        pitch=clamp_pitch(pitch+vertical*.05f);
    }
    void reticle(bool changed){alpha=changed?1.f:fmaxf(.5f,alpha-.05f);}
    void camera(const float *from,const float *dir,const float *feet,float height,
                float *eye,float *forward)const{
        eye[0]=feet[0];eye[1]=feet[1]+height;eye[2]=feet[2];
        if(amount>=1.f){
            const float cp=cosf(pitch);
            forward[0]=sinf(heading)*cp;forward[1]=-sinf(pitch);forward[2]=cosf(heading)*cp;
        }else{
            const float k=cosf(amount*pi*.5f+pi)+1.f;
            for(unsigned i=0;i<3;++i)eye[i]=from[i]+(eye[i]-from[i])*k;
            Rotation::from(atan2f(dir[0],dir[2]),pitch_of(dir)).blend(Rotation::from(heading,pitch),k,forward);
        }
    }
};
}
