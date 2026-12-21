#pragma once
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>

namespace eqoa_frontend { namespace battle_music {
// Pure Frontiers (feature0x100) control. No file decoder, worker, PCM mixer,
// hardware playback, command acceptance, or fake driver status lives here.
enum class Boundary {None,MissingSink,InvalidName,InvalidSlot,InvalidVolume,InvalidSelection,MissingRandom,InvalidRandom,UnsupportedFeature};
struct Event {
    // Flush represents the source's synchronous SendRpc(0) between Play and
    // SetVolume. The owner supplies the actual transport and ownership rules.
    enum class Kind {Command,Flush} kind=Kind::Command;
    unsigned command=0,count=0;
    std::uint32_t parameter=0;
    char name[32]{}; // Decoded Play payload name; unused RPC padding is outside this model.
};
struct Services {void(*emit)(const Event&,void*)=nullptr;std::int32_t(*random)(void*)=nullptr;void*context=nullptr;};
struct Stream {
    char requested[2][256]{},current[256]{},selected[256]{};
    std::int32_t fade_direction=0;
    float fade=0,bgm_volume=1,music_class_volume=1;
    std::uint32_t spu_buffer=0; // Actual original destination token, provided by the owner.
};
struct Battle {bool scene=false,device=false;std::int32_t track=-1,mode=0;};
inline bool name_valid(const char*text){if(!text)return false;for(unsigned i=0;i<32;++i)if(!text[i])return true;return false;}
inline bool volume_valid(float f){return std::isfinite(f)&&f>=0&&f<=1;}
inline Boundary request(Stream&s,unsigned slot,const char*name){
    if(slot>1)return Boundary::InvalidSlot;if(!name_valid(name))return Boundary::InvalidName;
    std::strcpy(s.requested[slot],name);return Boundary::None;
}
inline Boundary stop(Stream&s,unsigned slot){
    if(slot>1)return Boundary::InvalidSlot;
    if(s.requested[slot][0]&&std::strcmp(s.current,s.requested[slot])==0)s.fade_direction=-1;
    s.requested[slot][0]=0;return Boundary::None;
}
inline void command(const Services&c,unsigned id,unsigned count,std::uint32_t value,const char*name=nullptr){
    Event e;e.command=id;e.count=count;e.parameter=value;if(name)std::strcpy(e.name,name);c.emit(e,c.context);
}
inline Boundary stop_all(Stream&s,const Services&c){
    if(s.current[0]&&!c.emit)return Boundary::MissingSink;
    s.requested[0][0]=s.requested[1][0]=0;
    if(s.current[0]){command(c,14,1,0);s.current[0]=0;}return Boundary::None;
}
inline Boundary set_volume(Stream&s,float v){if(!volume_valid(v))return Boundary::InvalidVolume;s.bgm_volume=v;return Boundary::None;}
inline bool is_playing(const Stream&s){return s.current[0]!=0;}
inline void enable_fading(Stream&,int){} // SUPPORT0x8b7380 is actually an empty function.
inline Boundary validate(const Stream&s,const Services&c){
    // These authored bounds protect the portable owner; they are not source
    // success/failure results. The original disc requests all fit this domain.
    if(!c.emit)return Boundary::MissingSink;
    if(!name_valid(s.current)||!name_valid(s.requested[0])||!name_valid(s.requested[1]))return Boundary::InvalidName;
    if(!volume_valid(s.fade)||!volume_valid(s.bgm_volume)||!volume_valid(s.music_class_volume))return Boundary::InvalidVolume;
    return Boundary::None;
}
inline Boundary frame(Stream&s,const Services&c){
    const auto valid=validate(s,c);if(valid!=Boundary::None)return valid;
    if(s.current[0]){
        if(s.fade_direction==-1){
            volatile float next=s.fade-0.05f;s.fade=next;
            if(s.fade<=0){s.fade=0;s.fade_direction=0;command(c,14,1,0);s.current[0]=0;return Boundary::None;}
        }else if(s.fade_direction==1){
            volatile float next=s.fade+0.05f;s.fade=next;
            if(s.fade>=1){s.fade=1;s.fade_direction=0;}
        }
    }
    s.selected[0]=0;
    if(s.requested[0][0])std::strcpy(s.selected,s.requested[0]);
    else if(s.requested[1][0])std::strcpy(s.selected,s.requested[1]);
    if(std::strcmp(s.selected,s.current)!=0){
        if(!s.current[0]){
            std::strcpy(s.current,s.selected);command(c,13,9,s.spu_buffer,s.current);
            Event flush;flush.kind=Event::Kind::Flush;c.emit(flush,c.context);
            s.fade_direction=0;s.fade=1;
        }else s.fade_direction=-1;
    }
    volatile float a=s.bgm_volume*s.fade;
    volatile float b=a*s.music_class_volume;
    volatile float value=b*16383.0f;
    command(c,15,1,static_cast<std::uint32_t>(static_cast<std::int32_t>(value)));
    return Boundary::None;
}
inline Boundary process_status(Stream&s,std::uint32_t actual_driver_bgm_status,const Services&c){
    // Process0x8b6d48 clears current on a real returned zero before StreamBgm.
    // A still requested track is reissued after EOF; no file-loop guess needed.
    const auto valid=validate(s,c);if(valid!=Boundary::None)return valid;
    if(actual_driver_bgm_status==0)s.current[0]=0;
    return frame(s,c);
}
inline Boundary play(Battle&b,Stream&s,std::int32_t index,std::uint32_t flags,const Services&c){
    if(!b.scene||!b.device)return Boundary::None;
    if(!(flags&0x100))return Boundary::UnsupportedFeature;
    if(index< -1||index>9)return Boundary::InvalidSelection;
    if(index==9&&b.mode==0){
        if(!c.random)return Boundary::MissingRandom;
        const auto value=c.random(c.context);if(value<0)return Boundary::InvalidRandom;
        b.mode=3;b.track=value%8+1;
    }else if(index!=-1&&index!=9)b.track=index;
    if(b.track<0||b.track>8)return Boundary::InvalidSelection;
    if(b.track==0){b.mode=0;return stop(s,0);}
    char path[32];std::snprintf(path,sizeof path,"bgm\\battle%02d.bgm",int(b.track));
    return request(s,0,path);
}
inline Boundary battle_stop(Battle&b,Stream&s,std::uint32_t flags){
    if(!b.scene||!b.device)return Boundary::None;
    if(!(flags&0x100))return Boundary::UnsupportedFeature;
    b.mode=0;return stop(s,0);
}
inline Boundary battle_process(Battle&,std::uint32_t flags){return flags&0x100?Boundary::None:Boundary::UnsupportedFeature;}
inline Boundary unload(Battle&,std::uint32_t flags){return flags&0x100?Boundary::None:Boundary::UnsupportedFeature;}
inline Boundary preview(Battle&b,Stream&s,bool sound_tab,int selection,const Services&c){
    if(selection<0||selection>9)return Boundary::InvalidSelection;
    // SETUP0x40f4c8 deliberately does not preview the random-selection9 case.
    const auto r=sound_tab&&selection<9?play(b,s,selection,0x300,c):battle_stop(b,s,0x300);
    if(r!=Boundary::None)return r;return battle_process(b,0x300);
}
}}
