#include "options_blob.hpp"
#include <cstring>
#include <cmath>
namespace eqoa_frontend { namespace options {
namespace {
std::uint32_t u32(const Blob& b,unsigned n){return b.bytes[n]|(std::uint32_t(b.bytes[n+1])<<8)|(std::uint32_t(b.bytes[n+2])<<16)|(std::uint32_t(b.bytes[n+3])<<24);}
void put(Blob&b,unsigned n,std::uint32_t v){for(unsigned i=0;i<4;++i)b.bytes[n+i]=std::uint8_t(v>>(i*8));}
float f32(const Blob&b,unsigned n){std::uint32_t v=u32(b,n);float f;std::memcpy(&f,&v,4);return f;}
void putf(Blob&b,unsigned n,float f){std::uint32_t v;std::memcpy(&v,&f,4);put(b,n,v);}
}
void blob_defaults(Blob&b,std::uint32_t flags){std::memset(b.bytes,0,sizeof b.bytes);b.bytes[4]=(flags&0x100)?9:0;b.bytes[5]=1;put(b,8,0x3f800000);put(b,12,0x3f800000);b.bytes[0x97]=1;put(b,0x3fc,0x01234567);}
int blob_load_result(Blob&b,const std::uint8_t* data,int result,std::uint32_t flags,std::uint32_t disc){
    std::memset(b.bytes,0,sizeof b.bytes);
    if(result<0){blob_defaults(b,flags);return result;}
    if(result<0x400){blob_defaults(b,flags);return -1;}
    // A nonnegative full read requires the caller's actual1024-byte buffer.
    if(!data){blob_defaults(b,flags);return -1;}
    std::memcpy(b.bytes,data,sizeof b.bytes);
    if(u32(b,0)!=0||u32(b,0x3fc)!=0x01234567)blob_defaults(b,flags);
    // Match original unsigned DiscFlags branches and language-byte rules.
    if(disc<2)b.bytes[0x96]=0;
    else if(disc==2)b.bytes[0x96]=1;
    else if(disc==3&&!(b.bytes[0x96]>=1&&b.bytes[0x96]<=3))b.bytes[0x96]=1;
    return 0;
}
GameOptions blob_fields(const Blob&b){return {b.bytes[4],b.bytes[5],b.bytes[6],b.bytes[7],f32(b,8),f32(b,12),b.bytes[0x91],b.bytes[0x92],b.bytes[0x93],b.bytes[0x94],b.bytes[0x95],b.bytes[0x97]};}
void blob_update(Blob&b,const GameOptions&g){b.bytes[4]=g.battle_music;b.bytes[5]=g.sound_output;b.bytes[6]=g.third_person;b.bytes[7]=g.pitch_axis;putf(b,8,g.fx_volume);putf(b,12,g.music_volume);b.bytes[0x91]=g.soft_keyboard;b.bytes[0x92]=g.damage_disabled;b.bytes[0x93]=g.faction_disabled;b.bytes[0x94]=g.loot_disabled;b.bytes[0x95]=g.auto_attack;b.bytes[0x97]=g.vibration;}
bool fields_in_supported_domain(const GameOptions&g,std::uint32_t flags){
    return g.battle_music<((flags&0x100)?10:3)&&g.sound_output<2&&g.third_person<2&&g.pitch_axis<2&&g.soft_keyboard<2&&g.damage_disabled<2&&g.faction_disabled<2&&g.loot_disabled<2&&g.auto_attack<2&&g.vibration<2&&std::isfinite(g.fx_volume)&&std::isfinite(g.music_volume)&&g.fx_volume>=0&&g.fx_volume<=1&&g.music_volume>=0&&g.music_volume<=1;
}
} }
