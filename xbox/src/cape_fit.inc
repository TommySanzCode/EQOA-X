// Rebind the five optional community cape cuts to compatible player rigs.
// Geometry is consumed by draw_model before the next actor reuses the buffer.
namespace cape_fit {
struct Cut {const unsigned char *mesh;unsigned bytes;const float (*bind)[3];unsigned bones;float width,back,shoulder;};
struct Fit {unsigned model,bones;float width,back,shoulder;};
#include "cape_art.inc"

const Mesh *fit(unsigned model,unsigned shape,const EqoaSkinNode *nodes,unsigned bones,unsigned color){
    if(!nodes||!shape||shape>sizeof cuts/sizeof *cuts)return nullptr;
    unsigned first=0,last=sizeof fit_table/sizeof *fit_table;
    while(first<last){
        unsigned i=(first+last)/2;
        if(fit_table[i].model<model)first=i+1;else last=i;
    }
    if(first==sizeof fit_table/sizeof *fit_table)return nullptr;
    const Fit &dst=fit_table[first];
    if(dst.model!=model||dst.bones!=bones)return nullptr;
    const Cut &src=cuts[shape-1];
    alignas(16) static unsigned char block[8192];
    if(src.bytes>sizeof block)return nullptr;
    Mesh *m=reinterpret_cast<Mesh *>(block);
    // Rebinding reads only immutable bind coordinates for this model.
    // Keep the last successful fit in the existing scratch space. The
    // current actor's animated matrices are still applied at draw time.
    static unsigned last_model,last_shape,last_color;
    if(last_shape==shape&&last_model==model&&last_color==color)return m;
    last_shape=0;
    memcpy(block,src.mesh,src.bytes);
    unsigned map[43];
    for(unsigned i=0;i<src.bones;i++){
        map[i]=src.bones==bones?i:bones==40?onto40[i]:onto43[i];
        if(map[i]>=bones)return nullptr;
    }
    const unsigned chest=src.bones==40?2:3;
    const float *anchor=nodes[map[chest]].bind.value+5;
    const float scale=fminf(2.f,fmaxf(1.f,dst.width/src.width));
    const float dz=fminf(0.f,dst.back-(anchor[2]+scale*(src.back-src.bind[chest][2])));
    const float dy=fminf(0.f,dst.shoulder-(anchor[1]+src.shoulder-src.bind[chest][1]));
    for(unsigned v=0;v<m->vertices;v++){
        auto *p=const_cast<PackedVertex *>(packed_at(m,v));
        auto *bone=reinterpret_cast<unsigned char *>(p+1);
        float pos[3]={};unsigned sum=0;
        for(unsigned j=0;j<4;j++){
            const unsigned w=bone[4+j],i=bone[j];
            if(!w){bone[j]=0;continue;}
            if(i>=src.bones)return nullptr;
            const float *to=nodes[map[i]].bind.value+5;
            for(int k=0;k<3;k++)pos[k]+=(to[k]+(p->p[k]-src.bind[i][k])*(k==1?1.f:scale))*w;
            bone[j]=map[i];sum+=w;
        }
        if(!sum)return nullptr;
        p->p[0]=pos[0]/sum;p->p[1]=pos[1]/sum+dy;p->p[2]=pos[2]/sum+dz;
    }
    if(color)for(unsigned i=0;i<m->passes;i++){
        auto &layer=const_cast<Surface *>(surfaces(m))[i];
        for(int k=0;k<3;k++)layer.rgba[k]=(layer.rgba[k]*((color>>(24-8*k))&255)+127)/255;
    }
    last_model=model;last_color=color;last_shape=shape;
    return m;
}
}
