// Placed after actor poses and names, before the HUD and menu artwork.
namespace fight_ui {
using combat_view::Point;
struct State{
    combat_view::Ring ring;
    combat_view::Delta timer;
    combat_view::Number active[32];
    unsigned used,next[2],seen,epoch;
} state;
const float *position(unsigned id){
    if(id==s.player.who.id)return view.walker;
    auto *e=find(id);
    return e&&e->model?e->pos:nullptr;
}
const float *centre(unsigned id,const float *foot,float *joint){
    return actor_slot(id,4,joint)==2?joint+12:foot;
}
bool screen(const float *p,Point &at){
    float x,y;
    if(!project(p,x,y))return false;
    at={320+320*x,240-224*y};return true;
}
void track(Canvas &c,float dt){
    auto &ring=state.ring;
    const unsigned id=g.target;
    const bool self=id==s.player.who.id;
    auto *foot=id==none?nullptr:position(id);
    if(!foot){ring={};return;}
    if(self&&(g.first_person||g.aim.manual||g.body.inside)){
        ring.advance(id,-1,dt,true);return;
    }
    float joint[16];Point point;
    const auto *p=centre(id,foot,joint);
    if(!screen(p,point))return;
    float d2=0,depth=0;
    for(int i=0;i<3;++i){
        float v=p[i]-view.camera_origin[i];d2+=v*v;depth+=v*view.camera_direction[i];
    }
    // Use clip W, which is the forward distance even when a camera has
    // shifted to avoid a wall. Scaling along the ray keeps the same centre.
    const auto *m=view.combined;
    float w=m[3]*p[0]+m[7]*p[1]+m[11]*p[2]+m[15];
    const float d=sqrtf(d2);
    if(!(w>.01f&&d>.01f&&depth>0))return;
    const float k=d/(w*fmaxf(2.f,fminf(10.f,d)-1.f));
    auto *e=find(id);
    const auto &me=s.player.who;
    const int con=s.target_info&&(self||(e&&e->hp))?
        (s.field_caps&&s.target_con<6?int(s.target_con):
         combat_view::consider(me.level,self?me.level:e->level)):-1;
    ring.advance(id,con,dt,false);
    ring.draw(c,point,{320*fabsf(view.projection[0])*k,224*fabsf(view.projection[5])*k},g.tick-state.epoch);
}
void numbers(Canvas &c,bool visible){
    auto &v=state;
    if(g.options.damage_disabled){v.seen=s.hit_at;v.used=0;return;}
    if(s.hit_at-v.seen>32)v.seen=s.hit_at-32;
    while(v.seen!=s.hit_at){
        const auto &h=s.hits[v.seen++%32];
        const bool incoming=h.src!=s.player.who.id&&!(h.tag&192);
        if(incoming&&(h.dst!=s.player.who.id||g.first_person||g.aim.manual))continue;
        auto *foot=position(h.dst);
        if(!foot||v.used==32||g.tick-h.when>910)continue;
        auto &n=v.active[v.used++];
        n={h.dst,h.when,v.next[incoming],h.when^v.seen,h.amount,incoming,{},h.tag};
        v.next[incoming]=(v.next[incoming]+1)%3;
        float joint[16];auto *at=centre(h.dst,foot,joint);
        for(int k=0;k<3;k++)n.offset[k]=at[k]-foot[k];
    }
    unsigned kept=0;
    for(unsigned i=0;i<v.used;i++){
        const auto &n=v.active[i];
        auto *foot=position(n.id);
        const float t=(g.tick-n.when)*.0011f;
        if(!foot||t>=1)continue;
        v.active[kept++]=n;
        if(!visible||(n.incoming&&(g.first_person||g.aim.manual)))continue;
        float p[3];for(int k=0;k<3;k++)p[k]=foot[k]+n.offset[k];
        constexpr float bounce[]={.8f,1.f,1.25f};
        p[1]+=sinf(t*3.1415f*.7f)*bounce[n.slot];
        Point at;if(screen(p,at))combat_view::digits(c,n,t,at);
    }
    v.used=kept;
}
void draw(Canvas &c,bool visible){
    const float dt=state.timer.tick(g.tick);
    if(visible)track(c,dt);else state.ring={};
    numbers(c,visible);
}
}
