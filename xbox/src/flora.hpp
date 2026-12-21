#pragma once
// Input is a compact terrain recipe, never a list of fixed decorations.
// Recreate the same small set of plants each time the camera returns.
#include <cmath>
#include <cstdint>
#include "frustum.hpp"
namespace flora {
struct Header {unsigned magic,width,height,models,choices;};
struct Model {unsigned at,bytes;float center[3],radius;};
struct Choice {uint16_t model,end;float scale,jitter;};
struct Tri {uint16_t first,count;unsigned amount;float p[3][3];};
static_assert(sizeof(Tri)==44&&sizeof(Choice)==12&&sizeof(Model)==24);
struct Random {
    uint64_t state;
    unsigned next(){
        state=state*6364136223846793005ULL+1;
        return (state>>32)&1023;
    }
};
inline float inverse_length(float x,float y,float z){
    const float s=x*x+y*y+z*z;
    return s>0?1.f/sqrtf(s):0;
}
inline float cosine(float s){
    // Packed int16 input is always finite. Flat terrain and upright
    // plants need no library calls for either tilt axis.
    if(!s)return 1.f;
    const float square=1.f-s*s;
    return square>0?sqrtf(square):0.f;
}
struct Plant {
    float pos[3],scale;
    int16_t yaw_s,yaw_c,pitch_s,roll_s;
    unsigned model;
    void matrix(float *m)const{
        const float si=yaw_s/32767.f,ci=yaw_c/32767.f,sj=pitch_s/32767.f,sh=roll_s/32767.f;
        const float cj=cosine(sj),ch=cosine(sh);
        m[0]=(ch*ci+sh*sj*si)*scale;m[1]=sh*cj*scale;m[2]=(-ch*si+sh*sj*ci)*scale;m[3]=0;
        m[4]=(-sh*ci+ch*sj*si)*scale;m[5]=ch*cj*scale;m[6]=(sh*si+ch*sj*ci)*scale;m[7]=0;
        m[8]=cj*si*scale;m[9]=-sj*scale;m[10]=cj*ci*scale;m[11]=0;
        m[12]=pos[0];m[13]=pos[1];m[14]=pos[2];m[15]=1;
    }
};
inline int16_t packed(float v){return int16_t(fminf(1,fmaxf(-1,v))*32767.f+(v<0?-.5f:.5f));}
struct Swatch {
    int x,z;
    unsigned size;
    Plant plants[500];
    bool grow(int col,int row,const Tri *tris,unsigned n,const Choice *choices,unsigned count){
        size=0;x=col;z=row;
        Random r{uint32_t((row%50-25)*100+col%50-25)};
        for(unsigned j=0;j<n;++j){
            const Tri &t=tris[j];
            if(!t.count||t.first+t.count>count||t.amount>500-size)return false;
            float a[3],b[3];
            for(int k=0;k<3;k++){a[k]=t.p[1][k]-t.p[0][k];b[k]=t.p[2][k]-t.p[0][k];}
            float nx=b[1]*a[2]-b[2]*a[1],ny=b[2]*a[0]-b[0]*a[2],nz=b[0]*a[1]-b[1]*a[0];
            const float inv=inverse_length(nx,ny,nz);
            nx*=inv;ny*=inv;nz*=inv;
            for(unsigned i=0;i<t.amount;++i){
                const unsigned pick=r.next();
                unsigned at=t.first;
                while(at+1<unsigned(t.first+t.count)&&pick>=choices[at].end)++at;
                const Choice &d=choices[at];
                auto &p=plants[size++];
                p.model=d.model&32767;
                p.scale=fmaxf(0,d.scale*(d.jitter+1-d.jitter*r.next()*(1.f/1023.f)*2));
                const float h=6.2831855f*r.next()*(1.f/1023.f),si=sinf(h),ci=cosf(h);
                p.yaw_s=packed(si);p.yaw_c=packed(ci);
                p.pitch_s=p.roll_s=0;
                if(d.model&32768){
                    const float ex=ny*ci,ey=nz*si-nx*ci,ez=-ny*si;
                    const float l=inverse_length(ex,ey,ez);
                    p.pitch_s=packed((ex*nz-ez*nx)*l);
                    p.roll_s=packed(ey*l);
                }
                float u=r.next()*(1.f/1023.f),v=r.next()*(1.f/1023.f);
                if(u+v>1){u=1-u;v=1-v;}
                const float w=1-u-v;
                for(int k=0;k<3;k++)p.pos[k]=t.p[0][k]*w+t.p[1][k]*u+t.p[2][k]*v;
            }
        }
        return true;
    }
};
struct Visible {float distance2;const Plant *p;};
inline unsigned opacity(float d2){
    return d2<=100?255u:d2>=1600?0u:unsigned((40.f-sqrtf(d2))*8.5f+.5f);
}
struct Grid {
    Header h;
    Model models[96];
    float reach[96];
    Choice choices[128];
    Swatch cells[3][3];
    struct Row {int z;unsigned offset[701];} rows[3];
    Tri scratch[300];
    Visible visible[700];
    unsigned used;
    template<class File> bool load(File &f){
        used=0;
        for(auto &r:rows)r.z=-1;
        for(auto &r:cells)for(auto &s:r){s.x=s.z=-1;s.size=0;}
        if(!(f.read(0,&h,sizeof h)&&h.magic==0x314c4647&&h.width&&h.width<=700&&h.height&&h.height<=850&&
            h.models<=96&&h.choices<=128&&
            f.read(20,models,24*h.models)&&f.read(20+24*h.models,choices,12*h.choices)))return false;
        for(unsigned i=0;i<h.models;i++){
            // Each matrix column before scaling has components <= 2 in
            // magnitude. 4 > 2*sqrt(3), so this sphere about the plant
            // origin encloses the tilted model sphere at every angle.
            const auto &m=models[i];
            reach[i]=fabsf(m.radius)+4.f*(fabsf(m.center[0])+fabsf(m.center[1])+fabsf(m.center[2]));
        }
        return true;
    }
    template<class File> bool update(File &file,int cx,int cz){
        const unsigned index=20+24*h.models+12*h.choices;
        const unsigned data=index+4*(h.width*h.height+1);
        for(int z=cz-1;z<=cz+1;z++){
            if(unsigned(z)>=h.height)continue;
            int first=-1,last=-1;
            for(int x=cx-1;x<=cx+1;x++){
                if(unsigned(x)>=h.width)continue;
                const auto &s=cells[z%3][x%3];
                if(s.x==x&&s.z==z)continue;
                if(first<0)first=x;
                last=x;
            }
            if(first<0)continue;
            auto &row=rows[z%3];
            if(row.z!=z){
                row.z=-1;
                if(!file.read(index+4*z*h.width,row.offset,4*(h.width+1)))return false;
                row.z=z;
            }
            const unsigned begin=row.offset[first],end=row.offset[last+1];
            if(begin<data||end<begin||end-begin>sizeof scratch||end>file.bytes)return false;
            if(end!=begin&&!file.read(begin,scratch,end-begin))return false;
            for(int x=first;x<=last;x++){
                const unsigned start=row.offset[x],stop=row.offset[x+1];
                if(start<begin||stop<start||stop>end||(stop-start)%44||stop-start>4400)return false;
                Swatch &s=cells[z%3][x%3];
                if(!s.grow(x,z,scratch+(start-begin)/44,(stop-start)/44,choices,h.choices)){
                    s.x=-1;s.size=0;return false;
                }
            }
        }
        return true;
    }
    bool in_view(const Plant &p,const frustum::View &view)const{
        // Leave room for single-precision world coordinates and camera
        // transforms. Only a sphere crossing a plane needs the exact
        // transformed center. Preserve the original six-plane decision.
        const float r=reach[p.model]*p.scale+.25f;
        bool edge=false;
        for(const auto &plane:view.planes){
            const float d=plane.x*p.pos[0]+plane.y*p.pos[1]+plane.z*p.pos[2]+plane.w;
            const float t=r*plane.length;
            if(d < -t)return false;
            if(!(d>=t))edge=true;
        }
        if(!edge)return true;
        const Model &m=models[p.model];
        float matrix[16],center[3];
        p.matrix(matrix);
        for(int k=0;k<3;k++)center[k]=p.pos[k]+m.center[0]*matrix[k]+m.center[1]*matrix[k+4]+m.center[2]*matrix[k+8];
        return view.sphere(center,m.radius*p.scale);
    }
    void gather(int cx,int cz,const float *eye,const frustum::View &view){
        used=0;
        for(int z=cz-1;z<=cz+1;z++)for(int x=cx-1;x<=cx+1;x++){
            if(unsigned(x)>=h.width||unsigned(z)>=h.height)continue;
            const auto &s=cells[z%3][x%3];
            if(s.x!=x||s.z!=z)continue;
            for(unsigned i=0;i<s.size&&used<700;i++){
                const auto &p=s.plants[i];
                const float a=eye[0]-p.pos[0],b=eye[1]-p.pos[1],c=eye[2]-p.pos[2];
                const float d2=a*a+b*b+c*c;
                if(!(d2<1600)||p.model>=h.models||p.scale<=0)continue;
                if(in_view(p,view))visible[used++]={d2,&p};
            }
        }
        // Bounded heapsort. No frame allocations, farthest first for blending.
        const auto sink=[&](unsigned root,unsigned n){
            while(2*root+1<n){
                unsigned j=2*root+1;
                if(j+1<n&&visible[j+1].distance2<visible[j].distance2)++j;
                if(visible[root].distance2<=visible[j].distance2)break;
                Visible v=visible[j];visible[j]=visible[root];visible[root]=v;root=j;
            }
        };
        for(unsigned i=used/2;i>0;i--)sink(i-1,used);
        for(unsigned i=used;i>1;i--){
            Visible v=visible[i-1];visible[i-1]=visible[0];visible[0]=v;sink(0,i-1);
        }
    }
};
}
