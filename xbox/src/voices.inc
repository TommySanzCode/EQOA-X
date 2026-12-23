// ADPCM and tracker playback for world sounds. The catalogue is immutable
// while the audio device is active. Decoding only reads installed pages.
#include "audible.hpp"
namespace voices {
using namespace eqoa_frontend::ui_audio;
constexpr unsigned page_bytes=16384, streams=16;
struct Record {
    unsigned id,at,size,frames,rate,channels,codec,repeat;
    float volume,pan,radius,gain;
};
static_assert(sizeof(Record)==48);
client::File bank;
Record catalogue[1024];
audible::Requests<Record> effects;
bool previous_effects;
unsigned count,serial,seed=0x16062;
float fx_level,music_level,eye[3],right[2];
// Same per-channel filtered noise and gain ramp as weather_zones::WindBed.
float wind_level,wind_goal,wind_low[2];
unsigned wind_seed=0x9e3779b9u;
void wind(int32_t *mix,unsigned frames){
    if(wind_goal==0&&wind_level==0)return;
    for(unsigned i=0;i<frames;i++){
        wind_level+=fminf(.0003f,fmaxf(-.0003f,wind_goal-wind_level));
        for(unsigned side=0;side<2;side++){
            unsigned &v=wind_seed;v^=v<<13;v^=v>>17;v^=v<<5;
            float noise=(v/4294967295.f)*2-1;
            wind_low[side]=wind_low[side]*.994f+noise*.006f;
            mix[i*2+side]+=int(wind_low[side]*wind_level*20000);
        }
    }
}
bool stereo;
enum class Kind { Cue,Animation,Effect,Placed,Weather,Area,Actor };
struct Page {alignas(16) unsigned char data[page_bytes];};
Page cache[streams][2],scratch;
struct Voice {
    const Record *r;
    unsigned token,owner,cursor,step,phase,base[2],repeat;
    Kind kind;
    bool touched;
    int level[2];
    AdpcmHistory history[2];
    int16_t decoded[2][28],window[2][4];
    unsigned remaining;
    void set(float vol,float pan,int pitch=4096){
        float v=(kind==Kind::Area?music_level:fx_level)*vol*r->volume;
        const float p=stereo?fmaxf(-1,fminf(1,pan+r->pan)):0;
        level[0]=int(fmaxf(0,fminf(1,v*(1-p)))*16384);
        level[1]=int(fmaxf(0,fminf(1,v*(1+p)))*16384);
        step=unsigned(fmaxf(1,fminf(16383,pitch*(r->rate/48000.f))));
        touched=true;
    }
    unsigned byte()const{return r->codec?cursor*4:cursor/28*(16*r->channels);}
    bool advance(const Page *pages){
        if(cursor>=r->frames){
            if(!repeat){r=nullptr;return false;}
            cursor=repeat-1;
            remaining=0;
        }
        int16_t p[2];
        if(!remaining){
            unsigned address=byte(),slot=(address/page_bytes)&1;
            if(base[slot]!=address/page_bytes)return false;
            auto *src=pages[slot].data+address%page_bytes;
            if(r->codec){
                memcpy(p,src,4);
            }else{
                for(unsigned channel=0;channel<r->channels;channel++){
                    if(!decode_block(src+16*channel,history[channel],decoded[channel])){
                        r=nullptr;return false;
                    }
                }
                remaining=28;
            }
        }
        if(remaining){
            p[0]=decoded[0][28-remaining];
            p[1]=r->channels==1?p[0]:decoded[1][28-remaining];
            --remaining;
        }
        for(unsigned c=0;c<2;c++){
            auto *a=window[c];a[0]=a[1];a[1]=a[2];a[2]=a[3];a[3]=p[c];
        }
        ++cursor;
        return true;
    }
    void mix_into(const Page *pages,int32_t *out,unsigned n){
        while(n--){
            while(phase>=4096){
                if(!advance(pages))return;
                phase-=4096;
            }
            const int16_t *coeff=gaussian[phase>>4];
            for(unsigned c=0;c<2;c++){
                int x=0;
                for(int k=0;k<4;++k)x+=(window[c][k]*coeff[k])>>15;
                *out+++=(x*level[c])>>14;
            }
            phase+=step;
        }
    }
} slots[streams];
const Record *lookup(unsigned id){
    unsigned lo=0,hi=count;
    while(lo<hi){
        unsigned i=(lo+hi)/2;
        if(catalogue[i].id<id)lo=i+1;
        else hi=i;
    }
    return lo<count&&catalogue[lo].id==id?&catalogue[lo]:nullptr;
}
void open(const FrontLaunch &o){
    client::File f{};count=0;
    stereo=o.sound_output;fx_level=o.fx_volume;music_level=o.music_volume;
    if(f.open("data\\sounds.idx")&&f.bytes<=sizeof catalogue&&f.bytes%sizeof(Record)==0&&
       f.read(0,catalogue,f.bytes)&&bank.open("data\\sounds.bin")){
        count=f.bytes/sizeof(Record);
        for(unsigned i=0;i<count;i++){
            auto &r=catalogue[i];
            if(r.at>bank.bytes||r.size>bank.bytes-r.at||!r.frames||!r.channels||r.channels>2||
               r.codec>1||r.repeat>r.frames||
               (r.codec?r.frames!=r.size/4:r.frames%28||r.frames/28!=r.size/(16*r.channels))){
                count=0;break;
            }
        }
    }
    f.close();
}
void render(int16_t *data,unsigned n){
    // Add all voices at high precision and clamp once for SDL.
    int32_t sums[256];
    while(n){
        unsigned size=n>128?128:n;
        for(unsigned i=0;i<2*size;i++)sums[i]=data[i];
        for(unsigned i=0;i<streams;i++)if(slots[i].r)slots[i].mix_into(cache[i],sums,size);
        wind(sums,size);
        for(unsigned i=0;i<2*size;i++)data[i]=sums[i]<-32768?-32768:sums[i]>32767?32767:sums[i];
        data+=size*2;n-=size;
    }
}
Voice *find(Kind kind,unsigned owner){
    for(auto &v:slots)if(v.r&&v.kind==kind&&v.owner==owner)return &v;
    return nullptr;
}
Voice *handle(int id){
    for(auto &v:slots)if(v.r&&v.token==(unsigned)id)return &v;
    return nullptr;
}
Voice *start(Kind kind,unsigned owner,const Record *r,bool repeat=false,int offer=-1){
    if(!r)return nullptr;
    Voice *out=nullptr;
    for(auto &v:slots){
        if(!v.r){out=&v;break;}
        if(v.kind==Kind::Area||v.kind==Kind::Weather)continue;
        if(!out||v.level[0]+v.level[1]<out->level[0]+out->level[1])out=&v;
    }
    if(!out)return nullptr;
    if(out->r&&offer>=0&&offer<=out->level[0]+out->level[1])return nullptr;
    *out={};out->r=r;out->kind=kind;out->owner=owner;
    out->token=(++serial)&0x7fffffff;
    out->base[0]=out->base[1]=~0u;out->phase=4096;
    out->repeat=r->repeat?r->repeat:repeat?1:0;
    out->set(1,0);return out;
}
// A spell can create multiple positional sounds. Reconcile them once per
// frame under the existing audio lock and release casters that left earshot.
void apply_effects(){
    for(auto &v:slots)if(v.r&&v.kind==Kind::Effect)v.touched=false;
    for(unsigned i=0;i<effects.count;i++){
        const auto &s=effects.item[i];
        if(auto *v=find(Kind::Effect,s.owner))if(v->r==s.record)v->set(s.level,s.pan);
    }
    for(auto &v:slots)if(v.r&&v.kind==Kind::Effect&&!v.touched)v.r=nullptr;
    for(unsigned i=0;i<effects.count;i++){
        const auto &s=effects.item[i];
        if((!s.first&&!s.record->repeat)||find(Kind::Effect,s.owner))continue;
        Voice candidate{};
        candidate.kind=Kind::Effect;candidate.r=s.record;candidate.set(s.level,s.pan);
        const int offer=candidate.level[0]+candidate.level[1];
        if(offer)if(auto *v=start(Kind::Effect,s.owner,s.record,false,offer))v->set(s.level,s.pan);
    }
    effects.count=0;
}
void pump(){
    // Page ownership and lifetime decisions happen under SDL's lock.
    // Only the main thread may start a new voice or read from the disk.
    SDL_LockAudioDevice(device);
    if(effects.count||previous_effects){
        previous_effects=effects.count!=0;
        apply_effects();
    }
    for(unsigned i=0;i<streams;i++){
        Voice &v=slots[i];
        if(!v.r)continue;
        if((v.kind==Kind::Placed||v.kind==Kind::Weather||v.kind==Kind::Area||v.kind==Kind::Actor||
            (v.kind==Kind::Animation&&v.repeat))&&!v.touched){v.r=nullptr;continue;}
        v.touched=false;
        unsigned first=v.byte()/page_bytes;
        if(v.cursor>=v.r->frames&&v.repeat)
            first=(v.r->codec?4*(v.repeat-1):(v.repeat-1)/28*(16*v.r->channels))/page_bytes;
        for(unsigned page=first;page<=first+1;page++){
            const unsigned j=page&1;
            unsigned off=page*page_bytes;
            const auto *r=v.r;
            if(off>=r->size||v.base[j]==page)continue;
            unsigned bytes=r->size-off;
            if(bytes>page_bytes)bytes=page_bytes;
            SDL_UnlockAudioDevice(device);
            bool ok=bank.read(r->at+off,scratch.data,bytes);
            SDL_LockAudioDevice(device);
            if(!ok)v.r=nullptr;
            if(!v.r)break;
            memcpy(cache[i][j].data,scratch.data,bytes);v.base[j]=page;
        }
    }
    SDL_UnlockAudioDevice(device);
}
float spatial(const float *p,float radius,float &pan,unsigned flags=0x40000){
    const float x=eye[0]-p[0],y=eye[1]-p[1],z=eye[2]-p[2];
    float horizontal=x*x+z*z;
    pan=(flags&0x40000)&&horizontal>.000001f?(x*right[0]+z*right[1])/sqrtf(horizontal):0;
    if(radius<=0)return 0;
    float t=sqrtf(horizontal+y*y)/radius;
    if(t>=1)return 0;
    if(flags&0x80000)return 1-t*t*t*t;
    if(flags&0x100000){float u=1-t;return u*u*u*u;}
    return 1-t;
}
void queue_effect(unsigned owner,unsigned id,const float *p,float size,unsigned flags,bool first){
    const auto *r=lookup(id);if(!r)return;
    const float radius=size*r->radius;
    if(!(radius>0))return;
    const float x=p[0]-eye[0],y=p[1]-eye[1],z=p[2]-eye[2];
    const float d=x*x+y*y+z*z;
    if(d>=radius*radius)return;
    float pan=0,level=spatial(p,radius,pan,flags)*r->gain;
    effects.add({owner,r,d/(radius*radius),level,pan,first});
}
void positioned(Kind kind,unsigned owner,unsigned id,const float *p,float size,unsigned flags,bool first){
    auto *r=lookup(id);if(!r)return;
    float pan=0,level=spatial(p,size*r->radius,pan,flags)*r->gain;
    if(kind==Kind::Placed&&level<=0)return;
    SDL_LockAudioDevice(device);
    Voice *v=find(kind,owner);
    if(v&&v->r!=r){v->r=nullptr;v=nullptr;}
    if(!v&&(first||r->repeat))v=start(kind,owner,r);
    if(v)v->set(level,pan);
    SDL_UnlockAudioDevice(device);
}
void stop_actor(void *,int id){if(Voice *v=handle(id))v->r=nullptr;}
int play_actor(void *,int id){
    Voice *v=start(Kind::Animation,0,lookup((unsigned)id));
    return v?v->token:-1;
}
void configure(void *,int id,float vol,float pan,int pitch){
    if(Voice *v=handle(id))v->set(vol,pan,pitch);
}
int random_pitch(void *){seed=seed*1103515245u+12345u;return int(seed>>16);}
const EqoaSoundSink sink={nullptr,stop_actor,play_actor,configure,random_pitch};
} // voices
