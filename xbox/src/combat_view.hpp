#pragma once
#include <cmath>
#include "combat_art.hpp"

// Xbox reconstruction of VIClient::TrackTarget and VIClientPart4FD28.
// RGB with zero coverage is additive on the premultiplied HUD surface.
// Writing the same RGB increment directly also works in the low-memory path.
namespace combat_view {
constexpr unsigned none=~0u;
inline int bound(int i,int n){return i<0?0:i>n?n:i;}
inline unsigned channel(unsigned p,int i){return (p>>(16-i*8))&255;}
constexpr unsigned colors[]={0xff0000,0xffff00,0x808080,0x0000ff,0x00beff,0x008000};

// The Build 13b gateway carries the face, but omits the separate con byte.
// Mirror entity.ConColor and expLimit with the scene's level, never the face.
inline int consider(unsigned observer,unsigned level){
    if(!observer||!level||observer>255||level>255)return -1;
    int d=int(observer)-int(level);
    if(d<=-3)return 0;
    if(d<0)return 1;
    if(!d)return 2;
    if(d<=2)return 3;
    return d>3&&level<observer*3/4?5:4;
}
struct Delta{
    unsigned last=0;
    bool started=false;
    float history[7]={1/30.f,1/30.f,1/30.f,1/30.f,1/30.f,1/30.f,1/30.f};
    float tick(unsigned now){
        float dt=started?fminf(.1f,float(now-last)*.001f):0;
        started=true;last=now;
        float sum=0;
        for(float x:history)sum+=x;
        for(int i=6;i>0;--i)history[i]=history[i-1];
        history[0]=dt;return (sum+dt)*.125f;
    }
};
inline unsigned lerp(unsigned a,unsigned b,unsigned t){
    const unsigned mask=0xff00ff;
    unsigned rb=((a&mask)*(256-t)+(b&mask)*t)>>8;
    unsigned ga=(((a>>8)&mask)*(256-t)+((b>>8)&mask)*t)>>8;
    return (rb&mask)|((ga&mask)<<8);
}
inline unsigned sample(const unsigned *image,int w,int h,float u,float v){
    // texel centres, repeat sampling on the two spinning nodes
    int a=int((u+1)*w*256)-128,b=int((v+1)*h*256)-128;
    int x=(a>>8)&(w-1),y=(b>>8)&(h-1),r=(x+1)&(w-1),d=(y+1)&(h-1);
    return lerp(lerp(image[y*w+x],image[y*w+r],a&255),lerp(image[d*w+x],image[d*w+r],a&255),b&255);
}
struct Point {float x,y;};
struct Ring {
    unsigned id=none;
    float fade=1,color[3]={.5f,.5f,.5f};
    unsigned tint[3]={};
    void advance(unsigned who,int con,float dt,bool hidden){
        if(id!=who||hidden){*this=Ring{};id=who;}
        if(hidden){fade=0;return;}
        fade=fmaxf(0.f,fade-2.5f*dt);
        for(int k=0;k<3;k++){
            tint[k]=0;
            for(int layer=0;layer<2;layer++){
                if(unsigned(con)<6)color[k]+=(channel(colors[con],k)/255.f-color[k])*.05f;
                tint[k]+=unsigned(color[k]*255.f);
            }
        }
    }
    template<class Surface>
    void quad(Surface &c,Point at,Point density,float scale,int alpha,int node,int frame)const{
        if(!alpha||scale<=0)return;
        auto *axis=&combat_art::pose[frame][node*2];
        const float a=axis[0],b=axis[1],det=a*a+b*b;
        const float w=density.x*scale,h=density.y*scale,span=fabsf(a)+fabsf(b);
        if(!(w>.1f&&h>.1f&&w<4096&&h<4096))return;
        const int x0=bound(int(at.x-w*span),640),x1=bound(int(at.x+w*span)+1,640);
        const int y0=bound(int(at.y-h*span),480),y1=bound(int(at.y+h*span)+1,480);
        const float ux=a/(2*det*w),vx=b/(2*det*w),uy=-b/(2*det*h),vy=a/(2*det*h);
#ifdef XBOX
        c.prepare(x0,y0,x1-x0,y1-y0);
#endif
        const auto *image=node?combat_art::flash:combat_art::ring;
        const int side=node?64:128;
        for(int y=y0;y<y1;y++){
            float u=.5f+(x0+.5f-at.x)*ux+(y+.5f-at.y)*uy;
            float v=.5f+(x0+.5f-at.x)*vx+(y+.5f-at.y)*vy;
            for(int x=x0;x<x1;x++,u+=ux,v+=vx){
                if(u<0||v<0||u>=1||v>=1)continue;
                unsigned p=sample(image,side,side,u,v);
                if(!(p>>24))continue;
                unsigned &d=c.pixels[y*c.pitch+x],rgb=d&0xff000000;
                const float m=float((p>>24)*alpha)/(255.f*255.f*255.f);
                for(int k=0;k<3;k++){
                    const int add=int(channel(p,k)*(node?255:tint[k])*m+.5f);
                    rgb|=unsigned(bound(channel(d,k)+add,255))<<(16-8*k);
                }
                d=rgb;
            }
        }
    }
    template<class Surface>
    void draw(Surface &c,Point at,Point density,unsigned time)const{
        const int frame=int(fmodf(float(time),combat_art::period)*(256.f/combat_art::period))&255;
        const float t2=fade*fade;
        for(int i=0;i<2;i++){
            const float scale=i?1-fade:(1-t2)*2.2f;
            quad(c,at,density,scale,i?int((1-fade)*128):int(t2*255),0,frame);
            quad(c,at,density,scale,int(t2*255),1,frame);
        }
    }
};
struct Number {
    unsigned id,when,slot,seed;int amount;bool incoming;
    float offset[3];unsigned tag=0;
};
inline float opacity(float t){
    return fmaxf(0,fminf(1,fminf(t*5,2-2*t)));
}
// CLIENT uses a shaken triangle fan. Share the diagonal with complementary
// edge coverage and use a separate visual RNG to avoid touching gameplay.
template<class Surface>
void triangle(Surface &c,const Point *v,unsigned digit,unsigned rgb,unsigned alpha,int second){
    Point a=v[0],b=v[1+second],d=v[2+second];
    const int x0=bound(int(fminf(a.x,fminf(b.x,d.x))),640),x1=bound(int(fmaxf(a.x,fmaxf(b.x,d.x)))+1,640);
    const int y0=bound(int(fminf(a.y,fminf(b.y,d.y))),480),y1=bound(int(fmaxf(a.y,fmaxf(b.y,d.y)))+1,480);
    b.x-=a.x;b.y-=a.y;d.x-=a.x;d.y-=a.y;
    float det=b.x*d.y-b.y*d.x;
    if(fabsf(det)<.01f)return;
    det=1.f/det;
    constexpr int w=combat_art::sheet;
    for(int y=y0;y<y1;y++)for(int x=x0;x<x1;x++){
        float dx=x+.5f-a.x,dy=y+.5f-a.y;
        float j=(dx*d.y-dy*d.x)*det,k=(dy*b.x-dx*b.y)*det;
        if(j<0||k<0||j+k>1||(second&&k==0))continue;
        float u=((digit&3)+(second?j:j+k))*.25f;
        float t=((digit>>2)+(second?j+k:k))*.25f;
        const unsigned p=sample(combat_art::digits,w,2*w,u,t);
        unsigned ink=0;
        for(int l=0;l<3;l++)ink|=((channel(p,l)*channel(rgb,l)+127)/255)<<(16-8*l);
        c.blend(x,y,ink,((p>>24)*alpha+127)/255);
    }
}
template<class Surface>
void digits(Surface &c,const Number &n,float t,Point at){
    unsigned alpha=unsigned(opacity(t)*255);
    if(!alpha)return;
    unsigned rgb=n.amount>0?0x00ff00:n.incoming?0xcccc19:0xffffff;
    // numcolor::DEFAULTS only recolors mercenary damage and healing.
    unsigned kind=n.tag&63;
    if(!n.incoming&&(n.tag&192)==64&&kind&&kind<=7)rgb=kind>=6?0xb060ff:0x82beff;
    unsigned value=n.amount<0?0u-unsigned(n.amount):unsigned(n.amount);
    unsigned buf[10],len=0;
    do{buf[len++]=value%10;value/=10;}while(value);
    float scale=.9f+1.2f*t,shake=10*fmaxf(0,1-t/.6f);
    unsigned seed=n.seed+unsigned(t*30)*2654435761u;
    auto jitter=[&](){seed=seed*1664525u+1013904223u;return (int(seed>>24)-128)*(shake/128);};
    float x=at.x-(len*5+1)*scale,y=at.y-13*scale;
    while(len){
        Point p[4]={{x+jitter(),y+jitter()},{x+12*scale+jitter(),y+jitter()},
                    {x+12*scale+jitter(),y+24*scale+jitter()},{x+jitter(),y+24*scale+jitter()}};
        --len;
        for(int k=0;k<2;k++)triangle(c,p,buf[len],rgb,alpha,k);
        x+=10*scale;
    }
}
}
