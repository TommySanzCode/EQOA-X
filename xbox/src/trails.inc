// Weapon endpoint poses from 0x2C30 group members. Reconstruct the
// community VITrailFx sampling rules in a fixed pool on the Xbox.
namespace sweep {
struct Sample{float pos[2][3];unsigned at;};
struct Ribbon{
    unsigned id,action,item,frame,count,head,last_time;
    Sample samples[25];
};
Ribbon strips[16];
const weapons::Ends *ends(unsigned id){
    unsigned lo=0,hi=sizeof weapons::edges/sizeof *weapons::edges;
    while(lo<hi){
        unsigned k=(lo+hi)/2;
        if(weapons::edges[k].id<id)lo=k+1;
        else if(weapons::edges[k].id>id)hi=k;
        else return &weapons::edges[k];
    }
    return nullptr;
}
void transform(const float *p,const float *m,float *v){
    for(int j=0;j<3;j++)v[j]=p[0]*m[j]+p[1]*m[4+j]+p[2]*m[8+j]+m[12+j];
}
int active_hand(const Player &p){
    switch(p.player.state.current[0].slot){
    case 23:case 25:case 26:case 28:case 29:case 41:case 42:case 44:return 0;
    case 22:case 24:case 27:case 40:return 1;
    case 30:return 2;
    default:return -1;
    }
}
void sample(const Player &p,const Creature &c){
    const int hand=active_hand(p);
    if(hand<0)return;
    unsigned item=c.equipped[hand],node=(unsigned)p.head->item_nodes[hand];
    if(!item||!p.head->items||node>=p.head->bones)return;
    const auto *w=ends(item);if(!w)return;
    Ribbon *r=nullptr;
    for(auto &q:strips){
        if(!q.count){if(!r)r=&q;continue;}
        if(q.id==p.id&&q.item==item&&q.action==p.sprite.current_action&&frame-q.frame<=1){
            if(q.frame==frame)return;
            r=&q;break;
        }
    }
    if(!r)return;
    if(!r->count){r->id=p.id;r->action=p.sprite.current_action;r->item=item;r->head=0;}
    r->frame=frame;
    auto &cur=r->samples[r->head];
    for(unsigned k=0;k<2;k++){
        float local[3];
        transform(w->p[k],&p.skeleton[node].model.m[0][0],local);
        transform(local,p.world,cur.pos[k]);
    }
    // A warp or discontinuous server correction must not leave a streak
    // across the intervening landscape.
    if(r->count){
        auto &prev=r->samples[(r->head+24)%25];
        float d=0;
        for(unsigned j=0;j<3;j++){float a=cur.pos[0][j]-prev.pos[0][j];d+=a*a;}
        if(d>100||clock_ms-r->last_time>=400)r->count=0;
    }
    // VITrailFx::Update runs after AddSegment. The first sample starts at
    // age zero, later ones already include this frame's elapsed time.
    cur.at=r->count?r->last_time:clock_ms;
    r->last_time=clock_ms;r->head=(r->head+1)%25;if(r->count<25)r->count++;
}

// The two VITrailFx strips use opposite diagonals. The Xbox uses a
// double-sided triangle fan with additive blending. A fixed diagonal can
// make the two triangles overlap when a sword turns back across itself.
// Test the projected winding from the eye before the GPU's perspective
// divide. Opposite signs indicate triangles on the same side of an edge.
bool opposite(float a,float b){return (a<0&&b>0)||(a>0&&b<0);}
void vertex(TrailFan &to,unsigned i,const TrailFan &from,unsigned j){
    memcpy(to.p[i],from.p[j],12);
    memcpy(to.rgba[i],from.rgba[j],16);
}
void intersect(TrailFan &to,unsigned i,const TrailFan &from,unsigned a,unsigned b,float t){
    for(unsigned k=0;k<3;k++)to.p[i][k]=from.p[a][k]+t*(from.p[b][k]-from.p[a][k]);
    for(unsigned k=0;k<4;k++)to.rgba[i][k]=from.rgba[a][k]+t*(from.rgba[b][k]-from.rgba[a][k]);
}
unsigned triangulate(TrailFan *faces){
    auto &face=faces[0];
    const auto eye=shadow::point(camera);
    shadow::Point p[4];
    for(int i=0;i<4;i++)p[i]=shadow::point(face.p[i]);
    float area[4];
    for(int i=0;i<4;i++){
        const auto normal=cross(sub(p[(i+1)&3],p[i]),sub(p[(i+2)&3],p[i]));
        area[i]=dot(normal,sub(p[i],eye));
    }
    if(!opposite(area[0],area[2]))return 1;
    const TrailFan old=face;
    if(!opposite(area[1],area[3])){
        for(unsigned i=0;i<4;i++)vertex(face,i,old,(i+1)&3);
        return 1;
    }
    // Both diagonals fold. Intersect edge AB with the plane through
    // the eye and CD. Reuse this point on both halves: independently
    // rounding each edge in large world coordinates can open a seam.
    const unsigned a=opposite(area[0],area[3])?0:1,b=a+1,c=a+2,d=(a+3)&3;
    vertex(face,0,old,a);
    intersect(face,1,old,a,b,area[c]/(area[c]-area[b]));
    vertex(face,2,face,1);
    vertex(face,3,old,d);
    vertex(faces[1],0,face,1);
    vertex(faces[1],1,old,b);
    vertex(faces[1],2,old,c);
    vertex(faces[1],3,face,1);
    return 2;
}
void render(){
    static TrailFan quads[16*24];
    unsigned n=0;
    for(auto &r:strips){
        if(!r.count)continue;
        const auto at=[&](unsigned back)->const Sample &{return r.samples[(r.head+24-back)%25];};
        if(clock_ms-at(0).at>=400){r.count=0;continue;}
        while(r.count>2&&clock_ms-at(r.count-2).at>=400)r.count--;
        for(unsigned k=1;k<r.count;k++){
            if(n+2>sizeof quads/sizeof *quads){draw_ribbons(quads,n);n=0;}
            auto &face=quads[n];
            for(int i=0;i<4;i++){
                const auto &s=at(i<2?k-1:k);
                unsigned end=i==1||i==2;
                memcpy(face.p[i],s.pos[end],12);
                float v=end?0.f:.25f;
                face.rgba[i][0]=face.rgba[i][1]=face.rgba[i][2]=v;
                face.rgba[i][3]=fmaxf(0,1.f-(clock_ms-s.at)*.0025f);
            }
            n+=triangulate(&face);
        }
    }
    if(n)draw_ribbons(quads,n);
}
}
