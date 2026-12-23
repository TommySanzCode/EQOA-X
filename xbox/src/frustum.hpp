#pragma once
#include <cmath>
#include <cstring>

namespace frustum {
// video_begin maps the 448-line field projection to a 480-line target
// centered at y=240. Both 16-line margins can contain visible geometry.
// The portrait instead uses its own 262 x 348 viewport.
constexpr float field_y=240.f/224.f;
struct Plane {
    float x,y,z,w,length;
    bool high_x,high_y,high_z;
};
struct View {
    float matrix[16],limit_y;
    Plane planes[6];

    void set(const float *m,float limit){
        limit_y=limit;
        std::memcpy(matrix,m,sizeof matrix);
        // Row vectors. Pull +/- clip coordinate + limit * W into world space.
        for(unsigned i=0;i<6;++i){
            const unsigned k=i/2;
            const float sign=(i&1)?1.f:-1.f,scale=k==1?limit:1.f;
            Plane &p=planes[i];
            p.x=scale*m[3]+sign*m[k];p.y=scale*m[7]+sign*m[4+k];
            p.z=scale*m[11]+sign*m[8+k];p.w=scale*m[15]+sign*m[12+k];
            p.length=sqrtf(p.x*p.x+p.y*p.y+p.z*p.z);
            p.high_x=p.x>=0;p.high_y=p.y>=0;p.high_z=p.z>=0;
        }
    }
    bool box(const float *lo,const float *hi,float pad=0)const{
        const float *ends[]={lo,hi};
        for(const Plane &p:planes){
            const float t=p.w+p.x*ends[p.high_x][0]+p.y*ends[p.high_y][1]+p.z*ends[p.high_z][2];
            if(t < -pad*p.length)return false;
        }
        return true;
    }
    // The world shader interpolates fog by camera depth, not radial
    // distance. Keep an entire object if its nearest corner can still
    // contribute colour, including at the sides of the 640x480 image.
    bool beyond(const float *lo,const float *hi,float end)const{
        const float *m=matrix;
        const float x=m[3]>=0?lo[0]:hi[0],y=m[7]>=0?lo[1]:hi[1],z=m[11]>=0?lo[2]:hi[2];
        return x*m[3]+y*m[7]+z*m[11]+m[15]>end+2.f;
    }
    bool beyond(const float *center,float radius,float end)const{
        const float *m=matrix;
        return center[0]*m[3]+center[1]*m[7]+center[2]*m[11]+m[15]>end+radius+2.f;
    }
    bool sphere(const float *center,float radius)const{
        for(const Plane &p:planes){
            if(p.x*center[0]+p.y*center[1]+p.z*center[2]+p.w < -radius*p.length)return false;
        }
        return true;
    }
};

// actors_begin and media_render share a camera on the render thread.
// The matrix address is reused even when the camera moves.
inline const View &camera(const float *m,bool field){
    static View view{};
    const float limit=field?field_y:1.f;
    if(view.limit_y!=limit||std::memcmp(m,view.matrix,sizeof view.matrix))view.set(m,limit);
    return view;
}
}
