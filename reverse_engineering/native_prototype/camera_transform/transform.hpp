#ifndef EQOA_CAMERA_TRANSFORM_HPP
#define EQOA_CAMERA_TRANSFORM_HPP
#include "../heading_math/heading.hpp"
namespace eqoa_camera_transform {
using Vec3=eqoa_heading_math::Vec3;
struct CameraPrefix {std::uint32_t words[76]{};void set(unsigned offset,std::uint32_t value){words[offset/4]=value;}void setf(unsigned offset,float value){set(offset,eqoa_heading_math::bits(value));}void setv(unsigned offset,Vec3 value){setf(offset,value.x);setf(offset+4,value.y);setf(offset+8,value.z);}};
struct Axes {Vec3 right,up,direction;};
inline bool numerical(Vec3 value){return eqoa_movement_commands::numerical(value.x)&&eqoa_movement_commands::numerical(value.y)&&eqoa_movement_commands::numerical(value.z);}
inline bool normalize(Vec3& v){
    const float square=(v.x*v.x+v.y*v.y)+v.z*v.z;
    if(square==0.0f)return false;
    const float scale=1.0f/std::sqrt(square);v.x=v.x*scale;v.z=v.z*scale;v.y=v.y*scale;return true;
}
// Original VICamera::CalcAxes. Input, output axes and camera projection must
// be separate. The original zero vector completes with zero axes; it is not
// repaired into an invented usable view. Numerical rejection is authored.
inline bool calc_axes(CameraPrefix& camera,const Vec3& direction,Axes& axes){
    if(!numerical(direction))return false;
    axes.direction=direction;eqoa_camera_transform::normalize(axes.direction);camera.setv(8,axes.direction);
    const auto d=axes.direction;
    axes.right.z=d.x-d.y*0.0f;axes.right.x=d.y*0.0f-d.z;axes.right.y=(-d.x)*0.0f+d.z*0.0f;
    if(!eqoa_camera_transform::normalize(axes.right)){
        axes.right.z=d.x*0.0f-d.y;axes.right.y=(-d.x)*0.0f+d.z;axes.right.x=d.y*0.0f-d.z*0.0f;eqoa_camera_transform::normalize(axes.right);
    }
    const auto x=axes.right;
    axes.up.y=(-x.x)*d.z+x.z*d.x;axes.up.z=x.x*d.y-x.y*d.x;axes.up.x=x.y*d.z-x.z*d.y;return true;
}
// Original scalar portion of VICamera::Update after VIFrustum::Init and before
// sceVu0CopyMatrix: only position +1c, view matrix +30 and inverse-rigid +b0.
// Projection +70, combined +f0, frustum and matrix services are not synthesized.
inline bool write_transform_prefix(CameraPrefix& camera,const Vec3& position,const Axes& axes){
    if(!numerical(position)||!numerical(axes.right)||!numerical(axes.up)||!numerical(axes.direction))return false;
    const auto x=axes.right,y=axes.up,z=axes.direction;camera.setv(0x1c,position);
    camera.setf(0x30,x.x);camera.setf(0x34,y.x);camera.setf(0x38,z.x);camera.set(0x3c,0);
    camera.setf(0x40,x.y);camera.setf(0x44,y.y);camera.setf(0x48,z.y);camera.set(0x4c,0);
    camera.setf(0x50,x.z);camera.setf(0x54,y.z);camera.setf(0x58,z.z);camera.set(0x5c,0);
    camera.setf(0x60,((-position.x)*x.x+(-position.y)*x.y)+(-position.z)*x.z);
    camera.setf(0x64,((-position.x)*y.x+(-position.y)*y.y)+(-position.z)*y.z);
    camera.setf(0x68,((-position.x)*z.x+(-position.y)*z.y)+(-position.z)*z.z);camera.set(0x6c,0x3f800000);
    camera.setv(0xb0,x);camera.set(0xbc,0);camera.setv(0xc0,y);camera.set(0xcc,0);camera.setv(0xd0,z);camera.set(0xdc,0);camera.setv(0xe0,position);camera.set(0xec,0x3f800000);return true;
}
}
#endif
