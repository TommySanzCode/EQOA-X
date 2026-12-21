// Original PS2 block order and 48 kHz SPU voice mixer, feeding Xbox SDL.
// File I/O stays on the game thread. Only the inactive ring half is updated.
#include "sound.h"
#include "disk.hpp"
#include "stream_voice.hpp"
#include "ui_audio.hpp"
#include "song_state.hpp"
#include "audio_bus.hpp"
#include "ui_audio_gaussian.hpp"
#include "sky.h"
#include <cmath>
#include <SDL.h>
#include <cstdio>
#include <cstring>
#include <new>
extern "C" { volatile unsigned frontiers_audio[12]={0x31445541}; }
namespace {
namespace stream=eqoa_frontend::battle_stream;
eqoa_frontend::ui_audio::Mixer mix;
using SongBridge=eqoa_frontend::ui_audio::SongBridge;
SongBridge::Song pending{};
unsigned fade_in;
stream::Player bgm;
SDL_AudioDeviceID device;
client::File file{};
alignas(16) unsigned char chunk[stream::stereo_chunk_bytes];
unsigned at,playing_half,end_half=2,gain;
unsigned battle_setting;
bool playing,repeating,combat,lobby;
char track[96],battle[36];
// The two VI sound request slots share one stream. StreamBgm fades the
// previous voice to zero before starting the highest priority request.
// Keep the disc's per-process step, independent of the audio callback.
struct StreamFade {
    float level=1.f;
    bool falling=false;
    enum Step { Keep,Start,Silence };
    Step step(bool current,bool different,bool slot_stopped){
        if(!current){level=1.f;falling=false;return different?Start:Keep;}
        if(slot_stopped)falling=true;
        if(falling){
            level-=.05f;
            if(level<=0){level=0;falling=false;return Silence;}
        }
        if(different)falling=true;
        return Keep;
    }
    unsigned volume(unsigned maximum)const{return unsigned(level*float(maximum));}
} stream_fade;
#include "voices.inc"
#include "ambience.inc"
void callback(void*,Uint8 *data,int n){
    if(n<=0)return;
    mix.render(reinterpret_cast<int16_t*>(data),(unsigned)n/4,playing?&bgm:nullptr);
    voices::render(reinterpret_cast<int16_t*>(data),(unsigned)n/4);
    ++frontiers_audio[1];frontiers_audio[2]=mix.title_music().active;
    frontiers_audio[3]=unsigned(mix.title_music().ticks);frontiers_audio[4]=unsigned(mix.title_music().loops);
    frontiers_audio[5]=unsigned(mix.statistics().dropped_commands);
    frontiers_audio[6]=playing;
    if(fade_in){
        auto *pcm=reinterpret_cast<int16_t*>(data);
        for(int i=0;i<n/2&&fade_in;i+=2){
            int amplitude=12000-int(fade_in--);
            pcm[i]=int(pcm[i])*amplitude/12000;
            pcm[i+1]=int(pcm[i+1])*amplitude/12000;
        }
    }
    frontiers::output_channels(reinterpret_cast<int16_t*>(data),unsigned(n)/4,voices::stereo);
}
bool load(unsigned half){
    if(at==file.bytes){
        if(!repeating){
            end_half=half;
            memset(chunk,0,sizeof chunk);
        }else at=0;
    }
    if(at<file.bytes){
        if(!file.read(at,chunk,sizeof chunk))return false;
        at+=sizeof chunk;
    }
    stream::State state{};
    stream::Transfer left{},right{};
    if(!stream::begin(state,half,chunk,sizeof chunk,left))return false;
    SDL_LockAudioDevice(device);
    bool ok=bgm.transfer(chunk,sizeof chunk,left)&&
            stream::poll(state,1,right)==stream::Poll::SubmitRight&&
            bgm.transfer(chunk,sizeof chunk,right)&&
            stream::poll(state,1,right)==stream::Poll::Ready;
    SDL_UnlockAudioDevice(device);
    return ok;
}
void stop(){
    SDL_LockAudioDevice(device);
    playing=false;
    bgm.key_off();
    SDL_UnlockAudioDevice(device);
    file.close();
}
void begin(const char *name,bool loop){
    stop();snprintf(track,sizeof track,"%s",name);
    const char *p=track;
    while(*p=='\\'||*p=='/')p++;
    if(!*p||!file.open(p))return;
    if(!file.bytes||file.bytes%sizeof chunk){file.close();return;}
    // After stop(), the callback touches only the UI mixer.
    bgm.~Player();
    new(&bgm) stream::Player();
    playing_half=at=0;end_half=2;repeating=loop;
    if(!load(0)||!load(1)){file.close();return;}
    SDL_LockAudioDevice(device);
    bgm.set_volume(gain);
    bgm.set_pitch(0xeb3);bgm.key_on();playing=true;
    SDL_UnlockAudioDevice(device);
}
}
extern "C" void sound_pending(const unsigned char *data){
    std::memcpy(&pending,data,sizeof pending);
    frontiers_audio[7]=pending.tag==SongBridge::version;
    frontiers_audio[8]=unsigned(pending.sequence.ticks);
}
extern "C" void sound_start(const FrontLaunch *settings){
    if(device||SDL_InitSubSystem(SDL_INIT_AUDIO))return;
    SDL_AudioSpec spec{},out{};
    spec.freq=48000;spec.format=AUDIO_S16LSB;spec.channels=2;
    spec.samples=1024;spec.callback=callback;
    device=SDL_OpenAudioDevice(nullptr,0,&spec,&out,0);
    if(!device)return;
    mix.reset();mix.set_class_volume(0,settings->fx_volume);
    mix.set_class_volume(1,settings->music_volume);
    mix.set_output_mode(settings->sound_output);
    gain=(unsigned)(settings->music_volume*16383.f);
    if(gain>16383)gain=16383;
    voices::open(*settings);
    battle_setting=settings->battle_music;
    lobby=true;mix.start_title_music();mix.process();
    frontiers_audio[9]=SongBridge::restore(mix,pending);
    frontiers_audio[10]=unsigned(mix.title_music().ticks);
    frontiers_audio[11]=settings->sound_output;
    fade_in=12000;
    SDL_PauseAudioDevice(device,0);
}
extern "C" void sound_settings(const FrontLaunch *options){
    if(!device)return;
    SDL_LockAudioDevice(device);
    if(options->battle_music!=battle_setting){combat=false;battle_setting=options->battle_music;}
    voices::fx_level=options->fx_volume;voices::music_level=options->music_volume;
    mix.set_class_volume(0,voices::fx_level);mix.set_class_volume(1,voices::music_level);
    if(voices::stereo!=bool(options->sound_output)){
        voices::stereo=options->sound_output;mix.set_output_mode(voices::stereo);
    }
    gain=(unsigned)(options->music_volume*16383.f);
    if(gain>16383)gain=16383;
    if(playing)bgm.set_volume(stream_fade.volume(gain));
    SDL_UnlockAudioDevice(device);
}
extern "C" void sound_ui(unsigned id){
    if(!device)return;
    SDL_LockAudioDevice(device);mix.play(id);SDL_UnlockAudioDevice(device);
}
// Xbox-only server browser. Reuse the same disc sequence and SPU bank as
// the splash. Character previews and the field select their own disc tracks.
extern "C" void sound_lobby(int enabled){
    if(!device||lobby==bool(enabled))return;
    SDL_LockAudioDevice(device);
    lobby=enabled!=0;
    if(lobby)mix.start_title_music();
    else mix.stop_title_music();
    SDL_UnlockAudioDevice(device);
}
extern "C" void sound_frame(const char *name,int loop,int fighting,unsigned now){
    if(!device)return;
    if(!name)name="";
    if(fighting){
        unsigned song=battle_setting>=1&&battle_setting<=8?battle_setting:1+((now>>3)%8);
        if(!combat)snprintf(battle,sizeof battle,"BGM\\BATTLE%02u.BGM",song);
        name=battle;loop=1;
    }
    const bool stopped=combat&&!fighting&&strcmp(track,battle)==0;
    combat=fighting!=0;
    const bool changed=strcmp(name,track)!=0;
    auto next=stream_fade.step(playing,changed,stopped);
    if(next==StreamFade::Silence){stop();*track=0;}
    else if(next==StreamFade::Start)begin(name,loop!=0);
    SDL_LockAudioDevice(device);
    if(playing&&stream_fade.falling)bgm.set_volume(stream_fade.volume(gain));
    mix.process();
    unsigned half=bgm.next_byte(0)>=stream::channel_half_bytes;
    SDL_UnlockAudioDevice(device);
    if(playing&&half!=playing_half){
        unsigned vacant=playing_half;playing_half=half;
        if(half==end_half||!load(vacant))stop();
    }
}
extern "C" void sound_close(){
    if(device){
        stop();SDL_CloseAudioDevice(device);device=0;lobby=false;
        voices::bank.close();
        for(auto &v:voices::slots)v.r=nullptr;
        voices::ambient={};
        *track=0;combat=false;stream_fade={};
    }
}
extern "C" void sound_listener(const float *p,const float *dir,int inside,unsigned now){
    if(!device)return;
    using namespace voices;
    memcpy(eye,p,sizeof eye);
    float length=sqrtf(dir[0]*dir[0]+dir[2]*dir[2]);
    right[0]=length>0?dir[2]/length:1;right[1]=length>0?-dir[0]/length:0;
    SDL_LockAudioDevice(device);
    wind_goal=inside&&!lighting.submerged?lighting.wind_volume*music_level:0;
    if(inside)environment(now);
    else{
        ambient={};
        for(auto &v:slots)if(v.r&&v.kind!=Kind::Animation)v.r=nullptr;
    }
    SDL_UnlockAudioDevice(device);
}
extern "C" void sound_pump(){if(device)voices::pump();}
extern "C" void sound_cue(const char *name,float volume,float pan){
    if(!device)return;
    using namespace voices;
    SDL_LockAudioDevice(device);
    if(auto *v=start(Kind::Cue,0,lookup(eqoa_hash_resource_id(name))))v->set(volume,pan);
    SDL_UnlockAudioDevice(device);
}
extern "C" void sound_effect(unsigned owner,unsigned id,const float *pos,float size,unsigned flags,int first){
    if(device)voices::positioned(voices::Kind::Effect,owner,id,pos,size,flags,first);
}
extern "C" void sound_placed(unsigned owner,unsigned id,const float *pos,float size){
    if(device)voices::positioned(voices::Kind::Placed,owner,id,pos,size,0x40000,true);
}
extern "C" void sound_stop_effect(unsigned owner){
    if(!device)return;
    SDL_LockAudioDevice(device);
    if(auto *v=voices::find(voices::Kind::Effect,owner))v->r=nullptr;
    SDL_UnlockAudioDevice(device);
}
extern "C" void sound_actor(EqoaPlayer *p,const float *at,unsigned owner,unsigned continuous,float gain){
    if(!device)return;
    float pan=0,level=voices::spatial(at,50,pan);
    SDL_LockAudioDevice(device);
    eqoa_process_sounds(p,&voices::sink,level,pan);
    if(continuous&&level*gain>0&&!p->sprite->dead){
        auto *v=voices::find(voices::Kind::Actor,owner);
        auto *r=voices::lookup(continuous);
        if(v&&v->r!=r){v->r=nullptr;v=nullptr;}
        if(!v&&r)v=voices::start(voices::Kind::Actor,owner,r,true);
        if(v)v->set(level*gain,pan);
    }
    for(auto &layer:p->state.current){
        if(auto *v=voices::handle(layer.voice_handle))v->touched=true;
    }
    SDL_UnlockAudioDevice(device);
}
