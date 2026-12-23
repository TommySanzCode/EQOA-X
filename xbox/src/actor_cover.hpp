#pragma once
#include "occlusion.hpp"

// A view-local proof for a whole animated box, after the opaque world pass.
// A projected wall can span many tiny triangles. A centre ray by itself
// could hide someone peeking round a corner. Follow every edge which can
// cross the padded box, and fail open at any gap or unresolved boundary.
namespace actor_cover {
struct Plane {
    float x,y,c;
    float at(float u,float v)const{return x*u+y*v+c;}
    float radius(float u,float v)const{return fabsf(x)*u+fabsf(y)*v;}
};
struct Ray {float x,y,z;};
struct Point {Ray p;unsigned hash,code;};
inline Plane side(Ray a,Ray b){
    return {a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};
}
inline unsigned id(const float *v){
    unsigned a,b,c;
    memcpy(&a,v,4);memcpy(&b,v+1,4);memcpy(&c,v+2,4);
    return a*0x9e3779b9u+b*0x85ebca6bu+c*0x51d7348du;
}
struct Patch {
    Plane edge[3],depth;
    float det;
    uint16_t adjacent[3],mark;
};
struct Box {
    float x,y,hx,hy,front;
};
// This list stores only offsets of large opaque triangles. Exact mesh
// identity matters. Eye and placement affect the choice of candidates
// only. Their projection and depth are recomputed from this frame's draw.
struct List {
    static constexpr unsigned size=288;
    unsigned at,bytes,count;
    float eye[3];
    uint16_t index[size];
    void build(const Mesh *mesh,const float *origin,float scale){
        memcpy(eye,origin,sizeof eye);
        const auto *ix=mesh_indices(mesh);
        const float s2=scale*scale;
        count=0;
        for(unsigned j=0;j<mesh->passes;j++){
            const auto &s=surfaces(mesh)[j];
            if(!occlusion::solid(mesh,s))continue;
            for(unsigned k=s.first;k+2<s.first+s.indices;k+=3){
                if(ix[k]>=mesh->vertices||ix[k+1]>=mesh->vertices||ix[k+2]>=mesh->vertices)continue;
                const auto *a=packed_at(mesh,ix[k])->p,*b=packed_at(mesh,ix[k+1])->p,*c=packed_at(mesh,ix[k+2])->p;
                const float x=(b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1]);
                const float z=(b[2]-a[2])*(c[1]-a[1])-(c[2]-a[2])*(b[1]-a[1]);
                const float y=(b[0]-a[0])*(c[2]-a[2])-(c[0]-a[0])*(b[2]-a[2]);
                const float area=(x*x+z*z+y*y*.1f)*s2*s2;
                if(area<2.25f)continue;
                float dist=0;
                for(int l=0;l<3;l++){
                    float u=a[l]-eye[l],v=b[l]-eye[l],w=c[l]-eye[l];
                    float lo=u<v?u:v,hi=u>v?u:v;
                    if(w<lo)lo=w;
                    if(w>hi)hi=w;
                    const float d=lo>0?lo:hi<0?hi:0;
                    dist+=d*d;
                }
                dist*=s2;
                const float threshold=1.5f+.017f*dist;
                if(dist>30*30||area<threshold*threshold)continue;
                index[count++]=uint16_t(k);
                if(count==size)return;
            }
        }
    }
};
struct Cache {
    List lists[12];
    unsigned next,scan;
    void reset(){next=0;for(auto &l:lists)l.bytes=0;}
    const List *find(const Mesh *mesh,unsigned at,unsigned bytes,const Place &p,float sine,float cosine,const float *eye){
        if(!mesh||!bytes||mesh->skinned||!mesh->passes||mesh->indices>65535)return nullptr;
        const float scale=p.scale>0?p.scale:1,inv=1/scale;
        const float a=eye[0]-p.pos[0],b=eye[2]-p.pos[2];
        const float local[]={(cosine*a-sine*b)*inv*inv,(eye[1]-p.pos[1])*inv,(sine*a+cosine*b)*inv*inv};
        List *slot=nullptr;
        for(auto &l:lists)if(l.at==at&&l.bytes==bytes){
            float x=local[0]-l.eye[0],y=local[1]-l.eye[1],z=local[2]-l.eye[2];
            if((x*x+y*y+z*z)*scale*scale<=7*7)return &l;
            slot=&l;
        }
        if(mesh->indices>scan)return slot;
        scan-=mesh->indices;
        if(!slot){
            slot=&lists[next];
            next=(next+1)%12;
        }
        slot->at=at;slot->bytes=bytes;
        slot->build(mesh,local,scale);
        return slot;
    }
};
struct Field {
    Cache cache;
    float camera[3];
    static constexpr unsigned limit=96,capacity=480;
    Patch faces[limit];
    struct Link {uint16_t a,b;unsigned key;};
    // Local endpoints are valid for just one placement generation.
    // No streaming pointer survives the call.
    Link links[512];
    struct Cached {unsigned tag;Point p;};
    Cached recent[128];
    unsigned generation,count,budget;
    uint16_t serial;
    bool ready;
    void begin(){
        ready=false;count=serial=0;budget=capacity;cache.scan=3*2500;
    }
    static bool equal(const float *a,const float *b){return occlusion::Map::same(a,b);}
    void link(unsigned i,const Mesh *mesh,uint16_t a,uint16_t b,unsigned hash){
        auto &l=links[hash>>23];
        const auto match=[&](unsigned u,unsigned v){
            return u==v||equal(packed_at(mesh,u)->p,packed_at(mesh,v)->p);
        };
        if((l.key>>10)==generation&&match(a,l.b)&&match(b,l.a)){
            unsigned e=(l.key&1023)-1;
            if(!faces[e/3].adjacent[e%3]){
                faces[e/3].adjacent[e%3]=uint16_t(count+1);
                faces[count].adjacent[i]=uint16_t(e/3+1);
                return;
            }
        }
        l={a,b,(generation<<10)|(count*3+i+1)};
    }
    void add(const occlusion::Map &view,const Place &place,float sine,float cosine,
             const Mesh *mesh,unsigned at,unsigned bytes){
        if(!mesh||mesh->skinned||!mesh->passes||!budget||count==limit)return;
        auto list=cache.find(mesh,at,bytes,place,sine,cosine,camera);
        if(!list||!list->count)return;
        if(++generation>=65535){
            memset(recent,0,sizeof recent);memset(links,0,sizeof links);generation=1;
        }
        const auto *ix=mesh_indices(mesh);
        const float *m=view.proj;
        const float scale=place.scale>0?place.scale:1;
        for(unsigned t=0;t<list->count;t++){
            const unsigned k=list->index[t];
            if(!budget||count==limit)return;
            budget--;
            Point v[3];
            if(ix[k]>=mesh->vertices||ix[k+1]>=mesh->vertices||ix[k+2]>=mesh->vertices)continue;
            for(unsigned i=0;i<3;i++){
                unsigned idx=ix[k+i];
                const auto *raw=packed_at(mesh,idx)->p;
                auto &cached=recent[idx&127];
                if(cached.tag!=((generation<<16)|idx)){
                    const float x=place.pos[0]+cosine*raw[0]+sine*raw[2];
                    const float y=place.pos[1]+scale*raw[1];
                    const float z=place.pos[2]-sine*raw[0]+cosine*raw[2];
                    auto component=[&](unsigned a){return x*m[a]+y*m[4+a]+z*m[8+a]+m[12+a];};
                    const Ray r{component(0),component(1),component(3)};
                    const unsigned code=(r.x < -r.z)|((r.x>r.z)<<1)|
                        ((r.y < -1.08f*r.z)<<2)|((r.y>1.08f*r.z)<<3)|
                        ((r.z<.75f)<<4)|((r.z>45.f)<<5);
                    cached={generation<<16|idx,{r,id(raw),code}};
                }
                v[i]=cached.p;
            }
            if(v[0].code&v[1].code&v[2].code)continue;
            const Ray a=v[0].p,b=v[1].p,c=v[2].p;
            auto &f=faces[count];
            const Plane e=side(a,b);
            const float det=e.x*c.x+e.y*c.y+e.c*c.z;
            if(!(det>.05f))continue;
            const Plane g=side(b,c),h=side(c,a);
            // Ignore edge-on projections and thin trim. A missing
            // neighbour always keeps the actor visible.
            const Plane depth{e.x+g.x+h.x,e.y+g.y+h.y,e.c+g.c+h.c};
            if(!(depth.x*depth.x+depth.y*depth.y+depth.c*depth.c>=4.f))continue;
            f.edge[0]=e;f.edge[1]=g;f.edge[2]=h;f.depth=depth;f.det=det;
            f.mark=f.adjacent[0]=f.adjacent[1]=f.adjacent[2]=0;
            for(unsigned i=0;i<3;i++){
                unsigned q=(i+1)%3;
                link(i,mesh,ix[k+i],ix[k+q],v[i].hash+v[q].hash);
            }
            ++count;
        }
    }
    bool covers(const Box &b,unsigned seed){
        if(!++serial){
            for(unsigned i=0;i<count;i++)faces[i].mark=0;
            serial=1;
        }
        uint16_t stack[20];
        stack[0]=uint16_t(seed);faces[seed].mark=serial;
        unsigned next=1;
        for(unsigned i=0;i<next;i++){
            const auto &f=faces[stack[i]];
            // For a ray (x,y,1), intersection depth is det / dot(N,ray).
            // Bound it over the WHOLE rectangle, including the guard band.
            const float d=f.depth.at(b.x,b.y),r=f.depth.radius(b.hx,b.hy);
            if(!((d-r)*b.front>f.det&&(d+r)*.75f<f.det))return false;
            for(unsigned e=0;e<3;e++){
                const auto &edge=f.edge[e];
                if(edge.at(b.x,b.y)>edge.radius(b.hx,b.hy))continue;
                unsigned a=f.adjacent[e];
                if(!a)return false;
                if(faces[a-1].mark==serial)continue;
                if(next>=20)return false;
                faces[a-1].mark=serial;
                stack[next++]=uint16_t(a-1);
            }
        }
        return true;
    }
    bool hidden(const occlusion::Extent &e){
        const Box b{(e.x0+e.x1)/640.f,(e.y0+e.y1)/448.f,
                    (e.x1-e.x0+12.f)/640.f,(e.y1-e.y0+12.f)/448.f,e.near_z-.18f};
        for(unsigned i=0;i<count;i++){
            const auto &f=faces[i];
            if(f.edge[0].at(b.x,b.y)>=0&&f.edge[1].at(b.x,b.y)>=0&&
               f.edge[2].at(b.x,b.y)>=0&&covers(b,i))return true;
        }
        return false;
    }
};
static_assert(sizeof(Field)<=24*1024);
}
