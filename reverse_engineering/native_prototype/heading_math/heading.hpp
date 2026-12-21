#ifndef EQOA_ORIGINAL_HEADING_MATH_HPP
#define EQOA_ORIGINAL_HEADING_MATH_HPP
#include "../view_relative/relative.hpp"
namespace eqoa_heading_math {
using Vec3=eqoa_view_relative::Vec3;using HPR=eqoa_view_relative::HPR;
inline std::uint32_t bits(float v){std::uint32_t w;std::memcpy(&w,&v,4);return w;}
inline float number(std::uint32_t w){float v;std::memcpy(&v,&w,4);return v;}
inline bool finite(float v){return (bits(v)&0x7fffffffu)<0x7f800000u;}
struct Runtime {std::int32_t library_version=1,error_number=0;unsigned errno_calls=0;}; // counter is diagnostic
// Exact original boot-image atanf table words at 0x15dcc0..0x15dd08.
constexpr std::uint32_t table[]={0x3eed6338,0x3f490fda,0x3f7b985e,0x3fc90fda,0x31ac3769,0x33222168,0x33140fb4,0x33a22168,
    0x3eaaaaab,0xbe4ccccd,0x3e124925,0xbde38e38,0x3dba2e6e,0xbd9d8795,0x3d886b35,0xbd6ef16b,0x3d4bda59,0xbd15a221,0x3c8569d7};
inline float atanf_finite(float input){
    const auto raw=bits(input),absolute=raw&0x7fffffffu;float x=input;int id=-1;
    if(absolute>0x507fffffu)return raw&0x80000000u?-number(table[3])-number(table[7]):number(table[3])+number(table[7]);
    if(absolute<0x3ee00000u){if(absolute<=0x30ffffffu)return input;}
    else {
        x=number(absolute);
        if(absolute<0x3f980000u){
            if(absolute<0x3f300000u){id=0;x=((x+x)-1.0f)/(x+2.0f);}
            else{id=1;x=(x-1.0f)/(x+1.0f);}
        }else if(absolute<0x401c0000u){id=2;x=(x-1.5f)/(x*1.5f+1.0f);}
        else{id=3;x=-1.0f/x;}
    }
    const float square=x*x,fourth=square*square;
    const float odd=fourth*(number(table[9])+fourth*(number(table[11])+fourth*(number(table[13])+fourth*(number(table[15])+fourth*number(table[17])))));
    const float even=square*(number(table[8])+fourth*(number(table[10])+fourth*(number(table[12])+fourth*(number(table[14])+fourth*(number(table[16])+fourth*number(table[18]))))));
    if(id<0)return x-x*(even+odd);
    const float result=number(table[id])-((x*(even+odd)-number(table[id+4]))-x);
    return raw&0x80000000u?-result:result;
}
inline float ieee_atan2_finite(float y,float x){
    const auto xb=bits(x),yb=bits(y),ax=xb&0x7fffffffu,ay=yb&0x7fffffffu;
    if(xb==0x3f800000u)return atanf_finite(y);
    const auto quadrant=(yb>>31)|((xb>>30)&2u);
    if(!ay){if(quadrant==2)return number(0x40490fdau);if(quadrant==3)return number(0xc0490fdau);return y;}
    if(!ax)return number((yb&0x80000000u)|0x3fc90fdbu);
    const auto exponent_delta=(std::int32_t(ay)-std::int32_t(ax))>>23;
    float angle;
    if(exponent_delta>60)angle=number(0x3fc90fdcu);
    else if((xb&0x80000000u)&&exponent_delta < -60)angle=0.0f;
    else angle=atanf_finite(number(bits(y/x)&0x7fffffffu));
    if(quadrant==0)return angle;
    if(quadrant==1)return number(bits(angle)^0x80000000u);
    if(quadrant==2)return number(0x40490fdau)-(angle-number(0x34222168u));
    return (angle-number(0x34222168u))-number(0x40490fdau);
}
inline bool atan2f(Runtime& runtime,float y,float x,float& result){
    if(!finite(y)||!finite(x))return false;
    result=ieee_atan2_finite(y,x);
    // Original matherr returns zero, and its exception's return value starts at
    // double +0. Error state is caller-owned instead of using the host errno.
    if(runtime.library_version!=-1&&x==0.0f&&y==0.0f){runtime.error_number=33;++runtime.errno_calls;result=0.0f;}
    return true;
}
inline bool hpr(Runtime& runtime,const Vec3& v,HPR& out){
    if(!eqoa_movement_commands::numerical(v.x)||!eqoa_movement_commands::numerical(v.y)||!eqoa_movement_commands::numerical(v.z))return false;
    if(!atan2f(runtime,v.x,v.z,out.heading))return false;
    const float length=std::sqrt(v.x*v.x+v.z*v.z);float pitch;
    if(!atan2f(runtime,v.y,length,pitch))return false;
    out.pitch=-pitch;out.roll=0.0f;return true;
}
struct Service {Runtime& runtime;bool operator()(const Vec3& v,HPR& out){return hpr(runtime,v,out);}};
}
#endif
