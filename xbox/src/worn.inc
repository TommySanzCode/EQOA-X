// Particle attachments use the same pose matrices as the armature and gear.
// Slot numbers above 0x80000000 are kept separate from spell driver serials.
namespace attire {
constexpr unsigned total=sizeof(worn::bindings)/sizeof(worn::Binding);
unsigned first(unsigned model){
    unsigned lo=0,hi=total;
    while(lo<hi){unsigned i=(lo+hi)/2;if(worn::bindings[i].model<model)lo=i+1;else hi=i;}
    return lo;
}
void product(float *m,const float *a,const float *b){
    for(int i=0;i<4;i++)for(int j=0;j<4;j++)
        m[i*4+j]=a[i*4]*b[j]+a[i*4+1]*b[j+4]+a[i*4+2]*b[j+8]+a[i*4+3]*b[j+12];
}
bool joint(const Player &p,unsigned node,float *m){
    if(node>=p.head->bones)return false;
    product(m,&p.skeleton[node].model.m[0][0],p.world);return true;
}
unsigned hue(const PieceAura &a){
    return a.color[3]?0xff000000u|((unsigned)a.color[0]<<16)|((unsigned)a.color[1]<<8)|a.color[2]:0;
}
unsigned origin(const PieceAura &a){return a.source?a.source:0x88ec092du;}
const EmitterSource *pattern(unsigned src){
    unsigned i=first(src);
    if(i<total&&worn::bindings[i].model==src)return effect_source(worn::bindings[i].def);
    for(auto &q:worn::spells)if(q.spell==src)return effect_source(q.def);
    return effect_source(src);
}
void particles(const Player &p,const Creature &c,bool helmet){
    if(distance_squared(c.pos)>10000)return;
    for(unsigned i=first(c.model);i<total&&worn::bindings[i].model==c.model;i++){
        auto &b=worn::bindings[i];if((b.flags&2)&&!c.local)continue;
        float m[16];if(!joint(p,(unsigned)b.node,m))continue;
        effects_attached(effect_source(b.def),p.id,0x80000000u+i,m,pet_cloud(c.model,c.pet_rule,c.pet_paint),b.flags&1,!(b.flags&4));
    }
    if(!c.details)return;
    for(unsigned part=0;part<7;part++){
        if(part==6&&!helmet)continue;
        bool robe=(part==0||part==3)&&c.look.robe<4;
        auto &a=c.details->aura[part==6?5:part==5?7:robe?6:part];
        if(a.kind!=3&&a.kind!=4)continue;
        const auto *def=pattern(origin(a));if(!def)continue;
        unsigned count=part==6?1:(a.nodes?a.nodes:8);if(count>32)count=32;
        for(unsigned n=0;n<count;n++){
            unsigned node=part==6?8:p.head->emit[part][n];
            float m[16];if(!joint(p,node,m))break;
            memset(m,0,48);m[0]=m[5]=m[10]=1;
            effects_attached(def,p.id,0x81000000u+part*64+n,m,hue(a),0,1);
        }
    }
}
float length(const float *p){return sqrtf(p[0]*p[0]+p[1]*p[1]+p[2]*p[2]);}
const float *tip(unsigned id){
    auto *q=sweep::ends(id);if(!q)return nullptr;
    return q->p[length(q->p[0])>=length(q->p[1])?0:1];
}
void item(const Player &p,const Creature &c,unsigned hand,unsigned node){
    float mount[16];if(!joint(p,node,mount)||distance_squared(c.pos)>10000)return;
    unsigned id=c.equipped[hand];
    unsigned key=0x82000000u+hand*0x10000;
    for(unsigned i=first(id);i<total&&worn::bindings[i].model==id;i++){
        auto &b=worn::bindings[i];if(b.node>=0)continue;
        float m[16];product(m,b.member,mount);
        effects_attached(effect_source(b.def),p.id,key+i,m,0,0,-1);
    }
    if(!c.details||hand>2)return;
    const float *end=tip(id);float reach=end?length(end):0;
    for(unsigned pass=0;pass<2;pass++){
        auto &a=c.details->aura[9+(hand?1:0)+2*pass];
        if(a.kind!=3&&a.kind!=7&&a.kind!=9)continue;
        unsigned src=origin(a);if(src==id)continue;
        float ratio=a.nodes&&a.nodes<=100?a.nodes*.01f:0;
        const float *source_end=tip(src);
        float other=source_end?length(source_end):0;
        unsigned k=key+(pass+1)*0x1000;
        bool bound=false;
        for(unsigned i=first(src);i<total&&worn::bindings[i].model==src;i++){
            auto &b=worn::bindings[i];if(b.node>=0)continue;
            float v[16],m[16];memcpy(v,b.member,64);
            float dist=length(v+12);
            float scale=dist<=.001f?1:reach==0?0:ratio?ratio*reach/dist:other>.01f?reach/other:1;
            for(int j=12;j<15;j++)v[j]*=scale;
            product(m,v,mount);
            effects_attached(effect_source(b.def),p.id,k+i,m,hue(a),0,-1);bound=true;
        }
        if(bound)continue;
        float m[16];memcpy(m,mount,64);
        if(end)for(int j=0;j<3;j++)m[12+j]+=(ratio?ratio:1)*(end[0]*m[j]+end[1]*m[4+j]+end[2]*m[8+j]);
        for(auto &q:worn::spells)if(q.spell==src){
            effects_attached(effect_source(q.def),p.id,k++,m,hue(a),0,0);bound=true;
        }
        if(!bound)effects_attached(effect_source(src),p.id,k,m,hue(a),0,0);
    }
}
}
