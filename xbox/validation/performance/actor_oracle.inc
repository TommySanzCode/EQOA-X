#include <map>
#include <vector>
#include <algorithm>
namespace proof {
#include "opaque.inc"
static bool recording,checking;
static unsigned instance;
static char tag[80];
static float mat[16];
static FILE *rows;
void begin(const char *name,unsigned world,const float *camera){
    static unsigned previous=~0u;
    if(previous!=world){
        if(geo)fclose(geo);
        meshes.clear();previous=world;
        char file[80];snprintf(file,sizeof file,"data/w%u.geo",world);
        geo=fopen(file,"rb");assert(geo);
    }
    recording=true;checking=false;
    snprintf(tag,sizeof tag,"%s",name);
    memcpy(mat,camera,sizeof mat);
    memset(keep,0,sizeof keep);
    memset(owners,0,sizeof owners);
}
void surface(const Draw *d){
    if(!recording||d->kind!=MEDIA_WORLD)return;
    const auto *m=d->mesh;
    unsigned bytes=(const char*)(mesh_indices(m)+m->indices)-(const char*)m;
    Record r{d->geometry_offset,bytes,d->deferred,*d->place};
    draw(r,mat,false);
}
int checked(const float *lo,const float *hi,int skip){
    if(!checking)return skip;
    assert(geo);
    int left=640,right=-1,top=480,bottom=-1;
    float near=1e8;
    for(int i=0;i<8;i++){
        double x=i&1?hi[0]:lo[0],y=i&2?hi[1]:lo[1],z=i&4?hi[2]:lo[2];
        auto v=[&](int j){return x*mat[j]+y*mat[j+4]+z*mat[j+8]+mat[j+12];};
        double w=v(3);
        if(w<=.1){near=0;break;}
        near=std::min(near,float(w));
        double px=319.5+320*v(0)/w,py=239.5+224*v(1)/w;
        left=std::min(left,int(floor(px))); right=std::max(right,int(ceil(px)));
        top=std::min(top,int(floor(py)));bottom=std::max(bottom,int(ceil(py)));
    }
    int tested=0,open=0,mesh=-1,same=1;
    if(near>0)for(int y=std::max(0,top);y<=std::min(479,bottom);y++){
        for(int x=std::max(0,left);x<=std::min(639,right);x++){
            ++tested;
            if(keep[y][x]*(near-.02f)<=1)++open;
            if(mesh==-1)mesh=owners[y][x];
            else if((unsigned)mesh!=owners[y][x])same=0;
        }
    }
    fprintf(rows,"%s,%u,%d,%d,%d,%.3f,%d,%d,%d,%d,%d,%d,%.2f,%.2f,%.2f\n",tag,instance,skip,tested,open,near,left,top,right,bottom,same,mesh,lo[0],lo[1],lo[2]);
    return skip;
}
}
