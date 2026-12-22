// Host-validated, optional encounter overlays. The server owns every impact.
namespace warnings {
using encounter::live;

void dress(Creature &a,Appearance &copy){
    const auto *q=encounter::style(s.signals,a.instance,a.model);
    if(!q)return;
    a.color=q->color;
    if(!q->glow&&!q->source)return;
    if(a.details)copy=*a.details;
    copy.id=a.instance;
    auto &body=copy.aura[7];
    for(unsigned j=0;j<4;++j)body.color[j]=uint8_t(q->glow>>(24-8*j));
    body.kind=uint8_t(q->aura);body.nodes=uint8_t(q->aura>>8);body.source=q->source;
    const auto *p=body.color;
    if(p[3]&&(p[0]>48||p[1]>48||p[2]>48)){
        for(unsigned j=0;j<3;++j)a.emissive=(a.emissive<<8)|((p[j]*p[3]+127)/255);
    }
    a.details=&copy;
}

// Bound draw batches and floor probes. The outside edge follows the
// supplied radius, or the half width and forward extent of a breath.
struct Vertex {float x,y,z;};
static_assert(sizeof(Vertex)==12);
struct Batch{
    TrailFan data[24];unsigned n;
    void flush(){if(n){draw_ribbons(data,n);n=0;}}
    void quad(Vertex a,Vertex b,Vertex c,Vertex d,float red,float green,float blue,float opacity){
        if(n==24)flush();
        auto &q=data[n++];
        Vertex v[]={a,b,c,d};
        memcpy(q.p,v,sizeof v);
        for(auto &k:q.rgba){k[0]=red;k[1]=green;k[2]=blue;k[3]=opacity;}
    }
};
struct SurfaceSamples{
    unsigned since,instance,key,kind,steps,at;
    float y[96];
};
static SurfaceSamples floors[17];
static Batch batch;
static Vertex corner(const EncounterShape &r,unsigned j,unsigned steps,float inset){
    const auto *p=r.center;
    if(r.kind!=2){
        float theta=6.28318531f*(j%steps)/steps;
        return {p[0]+(r.radius-inset)*cosf(theta),p[1],p[2]+(r.radius-inset)*sinf(theta)};
    }
    unsigned count=steps/4,side=(j/count)&3;
    float t=float(j%count)/count;
    float w=r.width-inset,along=r.radius-inset;
    float x=side==0?inset+t*(along-inset):side==1?along:side==2?along-t*(along-inset):inset;
    float z=side==0?-w:side==1?(t*2-1)*w:side==2?w:(1-t*2)*w;
    return {p[0]+r.dx*x-r.dz*z,p[1],p[2]+r.dz*x+r.dx*z};
}
void shape(const EncounterRing &ring,SurfaceSamples &cache,unsigned steps,unsigned &budget){
    const auto &r=ring.shape;
    if(cache.since!=ring.since||cache.instance!=r.instance||cache.key!=r.key||cache.kind!=r.kind||cache.steps!=steps){
        cache={ring.since,r.instance,r.key,r.kind,steps,0,{}};
    }
    if(cache.at<steps&&budget){
        // Spread the first samples around the perimeter before filling gaps.
        for(unsigned n=0;n<4&&budget&&cache.at<steps;++n,++cache.at,--budget){
            unsigned j=(cache.at%4)*(steps/4)+cache.at/4;
            auto v=corner(r,j,steps,0);
            cache.y[j]=media_warning_surface(v.x,v.y,v.z);
        }
    }
    const float w=fminf(.85f,r.kind==2?fminf(r.radius*.25f,r.width*.5f):r.radius*.25f);
    const bool cold=r.kind==1;
    Vertex prev[4];
    for(unsigned j=0;j<=steps;++j){
        unsigned k=j%steps;
        const bool sampled=(k%(steps/4))*4+k/(steps/4)<cache.at;
        float y=(sampled?cache.y[k]:r.center[1])+.12f;
        Vertex edge[4];
        constexpr float band[]={1,.76f,.24f,0};
        for(unsigned i=0;i<4;++i){
            edge[i]=corner(r,k,steps,w*band[i]);edge[i].y=y;
            if(i&&j){
                bool color=i==2;
                batch.quad(prev[i-1],prev[i],edge[i],edge[i-1],
                    color?(cold?.48f:1.f):.012f,color?(cold?.87f:.18f):.023f,color?(cold?1.f:.18f):.055f,1);
            }
        }
        memcpy(prev,edge,sizeof prev);
    }
}
float glow(const FestiveBulb &b){
    bool top=(b.flags>>16)&1;
    unsigned mode=top?1:b.flags&255;
    float phase=(g.tick*.001f)/(top?3.f:b.period)+(top?0:((b.flags>>8)&255)/256.f);
    phase-=floorf(phase);
    if(mode==1){
        float u=sinf(phase*6.28318531f),v=.55f+.45f*u*sqrtf(fabsf(u));
        return top?.85f+.15f*v:v;
    }
    if(mode==2)return phase<.5f?1.f:.18f;
    if(mode==3){float v=1-phase;return .15f+.85f*v*v*v;}
    return 1;
}
void light(const FestiveBulb &b){
    Vertex at{b.pos[0],b.pos[1],b.pos[2]};
    float scale=1;
    if(b.id!=~0u){
        const Entity *e=find(b.id);
        if(!e||e->role>=2||e->model!=b.model||(e->status&1))return;
        float sn=sinf(e->heading),cs=cosf(e->heading);
        if(e->scale>0)scale=e->scale;
        at={e->pos[0]+scale*(at.z*sn+at.x*cs),e->pos[1]+scale*at.y,e->pos[2]+scale*(at.z*cs-at.x*sn)};
    }
    float x,y;
    float point3[]={at.x,at.y,at.z};
    if(!project(point3,x,y))return;
    const float radius=fminf(2.f,b.size*scale),power=glow(b)*b.bright;
    auto point=[&](float h,float w){
        auto &m=view.view;
        return Vertex{at.x+radius*(m[0]*w+m[1]*h),at.y+radius*(m[4]*w+m[5]*h),at.z+radius*(m[8]*w+m[9]*h)};
    };
    for(unsigned j=0;j<2;++j){
        float w=j?.31f:1.f;
        float a=fminf(1.f,(b.color&255)/255.f*power*(j?.93f:.19f));
        batch.quad(point(w,0),point(0,w),point(-w,0),point(0,-w),(b.color>>24)/255.f,((b.color>>16)&255)/255.f,((b.color>>8)&255)/255.f,a);
    }
}
void world(){
    unsigned active=0,probes=16;
    for(auto &q:s.signals.ground)if(live(g.tick,q.since,q.shape.ms))++active;
    if(!active&&!s.signals.lights)return;
    for(unsigned i=0;i<17;++i){
        auto &q=s.signals.ground[i];
        if(live(g.tick,q.since,q.shape.ms))shape(q,floors[i],active<=2?96:active<=6?48:24,probes);
        else q.shape.ms=0;
    }
    for(unsigned j=0;j<s.signals.lights;++j)light(s.signals.bulbs[j]);
    batch.flush();
}

bool anchor(unsigned who,bool player,int &x,int &y){
    const Entity *e=who?find(who):nullptr;
    if(who&&(!e||(e->role==2)!=player||!e->hp||(e->status&1)))return false;
    if(!who&&g.first_person)return false;
    const float *at=e?e->pos:view.walker;
    const unsigned id=e?e->id:s.player.who.id;
    float p[]={at[0],at[1]+2,at[2]},bone[16],u,v;
    if(actor_slot(id,3,bone)==2)for(unsigned j=0;j<3;++j)p[j]=bone[12+j]+.6f*bone[4+j];
    if(!project(p,u,v)||media_name_hidden(view.camera_origin,p,at,view.near_value))return false;
    x=320+int(320*u);y=240-int(224*v)-35;
    return x>=15&&x<625&&y>=29&&y<444;
}
void emblem(Canvas &c,int x,int y,bool ice,bool pointer){
    unsigned tint=ice?0xff42e8ff:0xffff7022;
    for(int i=-11;i<=11;++i){
        int w=11-abs(i);
        c.box(x-w-1,y+i,2*w+3,1,ink);
        if(w)c.box(x-w,y+i,2*w+1,1,tint);
    }
    c.box(x-1,y-6,3,8,ink);c.box(x-1,y+4,3,3,ink);
    if(pointer)for(int i=0;i<6;++i)c.box(x-5+i,y+12+i,11-2*i,1,tint);
}
void hud(Canvas &c){
    auto &a=s.signals;
    int x=0,y=0;
    for(unsigned i=0;i<a.count;++i){
        const auto &q=a.looks[i];
        if(!q.icon)continue;
        auto *e=find(q.id);
        if(!e||e->model!=q.model||!anchor(q.id,false,x,y))continue;
        // A whole item surface is 2:1. A spell is square. Neither uses
        // the inventory panel crop (the rat is carried on a 128x64 tile).
        const int w=q.aura&0x10000?40:20;
        if(const auto *tile=sheet(q.icon))c.blit(q.icon,x-w/2,y-10,0,0,tile->w,tile->h,w,20);
    }
    auto &st=a.sacrifice;
    if(st.stacks&&g.target==st.id){
        char line[36];snprintf(line,sizeof line,"Sacrifice x%u",st.stacks);c.center(76,line,gold,464);
    }
    auto &q=a.notice;
    if(live(g.tick,q.since,q.ms)){
        c.box(96,94,448,46,ink);c.wrap(102,96,436,q.line,2,ivory);
    }else q.ms=0;
    auto &m=a.marks;
    if(!live(g.tick,m.since,m.ms)){m.ms=0;return;}
    bool own=false,ice=m.kind==3;
    for(unsigned i=0;i<m.count;++i){
        unsigned id=m.ids[i];
        own|=id==0;
        if(anchor(id,true,x,y))emblem(c,x,y-1,ice,true);
    }
    if(own){
        unsigned sec=(m.ms-(g.tick-m.since)+999)/1000;
        unsigned color=sec<=2?gold:ice?0xff42e8ff:0xffff7022;
        char time[12];snprintf(time,sizeof time,"%us",sec);
        int y0=q.ms?151:104;
        c.box(208,y0,224,40,ink);c.box(209,y0+1,222,1,color);c.box(209,y0+38,222,1,color);
        emblem(c,228,y0+20,ice,false);
        c.center(y0+10,ice?"RIME MARK":"CINDER BRAND",ivory,310);
        c.center(y0+10,time,color,404);
    }
}
}
