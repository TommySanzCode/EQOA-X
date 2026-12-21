// Hardware-model portions adapted from PCSX2 SPU2 reference, GPL-3.0-or-later.
// SPDX-FileCopyrightText: 2002-2026 PCSX2 Dev Team
// Original game scheduling reconstructed separately; see audio_source/AUDIO_CONTRACT.md.
#include "ui_audio.hpp"
#include "ui_audio_assets.hpp"
#include "ui_audio_gaussian.hpp"
#include "../../frontend_next_research/battle_music/stream_voice.hpp"
#include <cstring>
#include <cmath>
namespace eqoa_frontend { namespace ui_audio {
static int32_t clamp16(int32_t x){return x<-32768?-32768:(x>32767?32767:x);}
static int32_t asr(int64_t x,unsigned n){return x>=0?int32_t(x>>n):-int32_t(((-x)+((int64_t(1)<<n)-1))>>n);}
static int32_t gain(int32_t x,int32_t g){return asr(int64_t(x)*g,15);}
static float multiply(float a,float b){volatile float v=a*b;return v;}
const Resource* resource(uint32_t id){for(const Resource& r:resources)if(r.id==id)return &r;return 0;}
bool decode_block(const uint8_t* b,AdpcmHistory& h,int16_t* out){
    if(!b||!out||(b[0]>>4)>4||h.recent<-32768||h.recent>32767||h.older<-32768||h.older>32767)return false;
    static const int coef[5][2]={{0,0},{60,0},{115,-52},{98,-55},{122,-60}};
    const int* c=coef[b[0]>>4];unsigned shift=b[0]&15;
    for(unsigned i=0;i<28;++i){int n=(b[2+i/2]>>((i&1)*4))&15;if(n>=8)n-=16;
        int32_t s=clamp16(asr(int64_t(n)*4096,shift)+asr(int64_t(c[0])*h.recent+int64_t(c[1])*h.older+32,6));
        out[i]=int16_t(s);h.older=h.recent;h.recent=s;
    }return true;
}
Mixer::Mixer(){reset();}
void Mixer::reset(){std::memset(this,0,sizeof(*this));serial_=0x16062;class_volume_[0]=class_volume_[1]=1;output_mode_=1;music_handle_=-1;}
bool Mixer::queue(const Command& c){
    // Original FUN_8b9490 silently drops when used + parameters +3 >=128.
    if(command_words_+c.count+3>=128){++stats_.dropped_commands;return false;}
    commands_[command_count_++]=c;command_words_+=c.count+2;++stats_.queued_commands;return true;
}
void Mixer::volume_command(Playback& p){
    volatile float intrinsic_times_play=1.0f*p.volume;
    if(p.music){const uint32_t vol=uint32_t(multiply(multiply(intrinsic_times_play,class_volume_[0]),255.0f));Command c={10,4,{uint32_t(p.mask&0xffffff),uint32_t(p.mask>>24),vol,output_mode_?127u:0u,0,0,0}};queue(c);return;}
    const uint32_t vol=uint32_t(multiply(multiply(intrinsic_times_play,class_volume_[0]),16383.0f));
    Command c={6,4,{p.channel,0xffffffffu,vol,0,0,0,0}};queue(c);
}
int32_t Mixer::play(uint32_t id){
    const Resource* r=resource(id);if(!r)return -1;
    int slot=allocate(1,127,id,false);if(slot<0)return -1;Playback& p=slots_[slot];unsigned channel=p.channel;
    // Word1 is an explicit resource token here, replacing the original SPU address.
    Command c={2,7,{channel,id,0xffffffffu,0,(11025u<<12)/48000u,uint32_t(multiply(class_volume_[0],16383.0f)),0}};queue(c);
    p.volume=r->ui_gain;volume_command(p);return p.handle;
}
int Mixer::allocate(unsigned needed,unsigned priority,uint32_t id,bool is_music){
    unsigned free=46-allocated_voices(),eligible=free;
    for(const Playback& p:slots_)if(p.allocated&&p.priority<=priority){uint64_t mask=p.mask;while(mask){eligible+=unsigned(mask&1);mask>>=1;}}
    if(eligible<needed)return -1;
    while(free<needed){int oldest=-1;for(unsigned i=0;i<46;++i)if(slots_[i].allocated&&slots_[i].priority<=priority&&(oldest<0||slots_[i].order<slots_[oldest].order))oldest=int(i);stop_slot(unsigned(oldest));++stats_.steals;free=46-allocated_voices();}
    uint64_t used=0;for(const Playback& p:slots_)if(p.allocated)used|=p.mask;
    uint64_t mask=0;unsigned first=46;for(unsigned i=0;i<46&&needed;++i)if(!(used&(uint64_t(1)<<i))){mask|=uint64_t(1)<<i;--needed;if(first==46)first=i;}
    unsigned slot=0;while(slots_[slot].allocated)++slot;
    Playback& p=slots_[slot];p.allocated=true;p.music=is_music;p.mask=mask;p.channel=first;p.priority=priority;p.effect=id;p.born=frame_;p.order=order_++;p.handle=int32_t(((serial_++&0x7fffff)<<8)|slot);p.volume=1;return int(slot);
}
int32_t Mixer::start_title_music(){stop_title_music();int slot=allocate(9,0,0xcfa4ffe0,true);if(slot<0)return -1;Playback& p=slots_[slot];music_handle_=p.handle;
    Command c={8,7,{uint32_t(p.mask&0xffffff),uint32_t(p.mask>>24),0xcfa4ffe0,1,4096,uint32_t(multiply(class_volume_[0],255.0f)),output_mode_?127u:0u}};queue(c);return p.handle;
}
void Mixer::stop_title_music(){if(music_handle_!=-1)stop(music_handle_);music_handle_=-1;}
bool Mixer::set_class_volume(unsigned c,float x){
    if(c>1||!std::isfinite(x)||x<0||x>1)return false;
    class_volume_[c]=x;if(c==0){
        // Original active-list order; physical slot order can differ after steals.
        uint64_t previous=0;bool first=true;for(unsigned n=0;n<46;++n){int best=-1;for(unsigned i=0;i<46;++i)if(slots_[i].allocated&&(first||slots_[i].order>previous)&&(best<0||slots_[i].order<slots_[best].order))best=int(i);
            if(best<0)break;
            volume_command(slots_[best]);previous=slots_[best].order;first=false;}
    }return true;
}
void Mixer::set_output_mode(int mode){output_mode_=mode;uint64_t previous=0;bool first=true;
    for(unsigned n=0;n<46;++n){int best=-1;for(unsigned i=0;i<46;++i)if(slots_[i].allocated&&(first||slots_[i].order>previous)&&(best<0||slots_[i].order<slots_[best].order))best=int(i);if(best<0)break;volume_command(slots_[best]);previous=slots_[best].order;first=false;}
}
void Mixer::stop_slot(unsigned i){Playback& p=slots_[i];uint64_t mask=p.mask;Command c={4,2,{uint32_t(mask&0xffffff),uint32_t(mask>>24),0,0,0,0,0}};if(p.music){Command xm=c;xm.id=9;queue(xm);}
    // VISoundDevice::StopChannels merges into the first existing command4,
    // even across later play commands. Only an absent stop needs queue space.
    bool merged=false;for(unsigned n=0;n<command_count_;++n)if(commands_[n].id==4){commands_[n].words[0]|=c.words[0];commands_[n].words[1]|=c.words[1];merged=true;break;}
    if(!merged)queue(c);
    p.allocated=false;}
void Mixer::stop(int32_t handle){for(unsigned i=0;i<46;++i)if(slots_[i].allocated&&slots_[i].handle==handle){stop_slot(i);return;}}
unsigned Mixer::allocated_voices()const{unsigned n=0;for(const Playback& p:slots_)if(p.allocated){uint64_t mask=p.mask;while(mask){n+=unsigned(mask&1);mask>>=1;}}return n;}
void Mixer::execute(const Command& c){
    if(c.id==2){Voice& v=voices_[c.words[0]];v.sample=resource(c.words[1]);v.pitch=uint16_t(c.words[4]);v.left=v.right=uint16_t(c.words[5]>16383?16383:c.words[5]);v.key_on=true;}
    else if(c.id==6){Voice& v=voices_[c.words[0]];v.left=v.right=uint16_t(c.words[2]>16383?16383:c.words[2]);}
    else if(c.id==4){uint64_t mask=uint64_t(c.words[0])|(uint64_t(c.words[1])<<24);for(unsigned i=0;i<46;++i)if(mask&(uint64_t(1)<<i))voices_[i].key_off=true;}
    else if(c.id==8){uint64_t mask=uint64_t(c.words[0])|(uint64_t(c.words[1])<<24);unsigned n=0;for(unsigned i=0;i<46;++i)if(mask&(uint64_t(1)<<i))music_channels_[n++]=i;music_.start(c.words[5],c.words[6]);}
    else if(c.id==9){music_.stop();}
    else if(c.id==10){if(music_.active){music_.volume=c.words[2];music_.pan=c.words[3];}}
}
bool Mixer::queue_stream(const Command&c){
    if(!((c.id==13&&c.count==9)||(c.id==14&&c.count==1)||(c.id==15&&c.count==1)))return false;
    return queue(c);
}
TransportView Mixer::transport()const{return {submitted_count_!=0,transport_fault_,reported_bgm_,submitted_count_,submitted_cursor_,batches_,busy_flushes_};}
void Mixer::cancel_transport(){
    command_count_=command_words_=submitted_count_=submitted_cursor_=0;
    submitted_started_=transport_fault_=reported_bgm_=false;
}
void Mixer::capture_status(bool bgm){
    reported_mask_=0;for(unsigned i=0;i<46;++i)if(voices_[i].envelope!=0)reported_mask_|=uint64_t(1)<<i;
    reported_music_=music_.active;reported_bgm_=bgm;
}
bool Mixer::service(const StreamServices&s,bool blocking){
    if(transport_fault_)return false;
    if(!submitted_count_)return true;
    if(!s.command||!s.file_open){transport_fault_=true;return false;}
    while(submitted_cursor_<submitted_count_){
        const auto&c=submitted_[submitted_cursor_];
        if(c.id>=13&&c.id<=15){
            const bool first=!submitted_started_;submitted_started_=true;
            const auto result=s.command(c,blocking,first,s.context);
            if(result==CommandResult::Failed){transport_fault_=true;return false;}
            if(result==CommandResult::Pending){if(blocking){transport_fault_=true;return false;}return true;}
        }else execute(c);
        ++submitted_cursor_;submitted_started_=false;
    }
    // SNDDRV constructs its returned status after ALL commands, not where the
    // no-op command3 appears. Native async admission does not publish it early.
    capture_status(s.file_open(s.context));submitted_count_=submitted_cursor_=0;
    return true;
}
int Mixer::send(bool blocking,const StreamServices&s){
    if(submitted_count_){++busy_flushes_;return -1;}
    if(!command_count_)return -2;
    if(transport_fault_||!s.command||!s.file_open)return -3;
    std::memcpy(submitted_,commands_,command_count_*sizeof(Command));submitted_count_=command_count_;
    submitted_cursor_=0;submitted_started_=false;command_count_=command_words_=0;++batches_;
    if(blocking&&(!service(s,true)||submitted_count_))return -3;
    return 0;
}
void Mixer::process(const StreamServices* stream){
    // The EE cleans from the preceding RPC's ENVX status; startup gets3frames.
    uint64_t previous=0;bool first=true;for(unsigned n=0;n<46;++n){int best=-1;for(unsigned i=0;i<46;++i)if(slots_[i].allocated&&(first||slots_[i].order>previous)&&(best<0||slots_[i].order<slots_[best].order))best=int(i);if(best<0)break;
        Playback& p=slots_[best];previous=p.order;first=false;bool alive=p.music?reported_music_:(reported_mask_&p.mask)!=0;if(!alive&&int32_t(frame_-p.born)>2)stop_slot(unsigned(best));}
    if(stream&&stream->process)stream->process(stream->context);
    Command status={3,0,{0,0,0,0,0,0,0}};queue(status);
    if(stream){send(false,*stream);++frame_;return;}
    for(unsigned i=0;i<command_count_;++i)execute(commands_[i]);
    command_count_=command_words_=0;
    capture_status(false);++frame_;
}
void Mixer::envelope_tick(Voice& v){
    // Exact original LIBSD Init ADSR1=ADSR2=0; reference-model behavior for those registers.
    if(v.phase==1){v.envelope+=14336;if(v.envelope>=32767){v.envelope=32767;v.phase=2;}}
    else if(v.phase==2){v.envelope+=asr(int64_t(-16384)*v.envelope,15);if(v.envelope<=2048)v.phase=3;}
    else if(v.phase==3){v.envelope+=14336;if(v.envelope>32767)v.envelope=32767;}
    else if(v.phase==4){v.envelope-=16384;if(v.envelope<=0){v.envelope=0;v.phase=0;}}
}
int32_t Mixer::voice_sample(Voice& v){
    if(v.key_off){if(v.phase)v.phase=4;v.key_off=false;}
    if(v.key_on){v.phase=1;v.envelope=0;v.fraction=0;v.read=v.write=0;v.block=v.offset=v.loop_block=0;v.decoded=false;v.flags=0;v.history={0,0};v.key_on=false;}
    if(!v.phase||!v.sample)return 0;
    // Same12sample decode FIFO threshold,4sample fetch, and endblock mute point
    // as the pinned reference. Flag1 can mute while decoded FIFO samples remain.
    if(int32_t(v.write-v.read)<=12){
        if(!v.decoded){if((size_t(v.block)+1)*16>v.sample->byte_count){v.phase=0;v.envelope=0;return 0;}
            const uint8_t* b=v.sample->bytes+v.block*16;v.flags=b[1];if(v.flags&4)v.loop_block=v.block;if(!decode_block(b,v.history,v.decoded28)){v.phase=0;v.envelope=0;return 0;}v.decoded=true;}
        for(unsigned j=0;j<4;++j)v.fifo[(v.write+j)&31]=v.decoded28[v.offset+j];
        v.write+=4;v.offset+=4;
        if(v.offset==28){v.offset=0;v.decoded=false;++v.block;if(v.flags&1){if(v.flags&2)v.block=v.loop_block;else{v.phase=0;v.envelope=0;}}}
    }
    int32_t value=0;
    if(v.phase){unsigned phase=(v.fraction&0xff0)>>4;for(unsigned j=0;j<4;++j)value+=gain(v.fifo[(v.read+j)&31],gaussian[phase][j]);envelope_tick(v);value=gain(value,v.envelope);}
    v.fraction+=(v.pitch>0x3fff?0x3fff:v.pitch);v.read+=v.fraction>>12;v.fraction&=4095;return value;
}
void Mixer::music_timer(){MusicChange changes[9];if(!music_.timer(changes))return;for(unsigned i=0;i<9;++i)if(changes[i].write){const MusicChange& c=changes[i];Voice& v=voices_[music_channels_[i]];v.left=c.left;v.right=c.right;v.pitch=c.pitch;if(c.restart){v.sample=music_resource(c.instrument);v.key_on=true;}}}
void Mixer::render_all(int16_t* out,size_t frames,battle_stream::Player* battle){
    // Retain FRT3's contiguous high-occupancy kernel. Keeping it separate avoids
    // active-list indirection and register pressure in the dense-voice case.
    for(size_t f=0;f<frames;++f){if((stats_.rendered_frames+f+1)%480==0)music_timer();int32_t left[2]={0,0},right[2]={0,0};for(unsigned i=0;i<46;++i){Voice& v=voices_[i];int32_t x=voice_sample(v);left[i/24]+=gain(x,int32_t(v.left)*2);right[i/24]+=gain(x,int32_t(v.right)*2);}
        if(battle){int32_t l=0,r=0;battle->sample(l,r);left[1]+=l;right[1]+=r;}
        int32_t l0=gain(gain(clamp16(left[0]),32766),32767),r0=gain(gain(clamp16(right[0]),32766),32767);
        out[f*2]=int16_t(gain(clamp16(clamp16(left[1])+l0),32766));out[f*2+1]=int16_t(gain(clamp16(clamp16(right[1])+r0),32766));
    }stats_.rendered_frames+=frames;
}
void Mixer::render(int16_t* out,size_t frames,battle_stream::Player* battle){
    if(!out)return;
    // With the sequencer stopped and no pending voice transitions, every
    // voice_sample call and inactive timer is a no-op. Preserve the sample
    // clock (including the next 480-frame music boundary) without visiting
    // all 46 silent voices for each sample during legal/EULA screens.
    bool idle=!music_.active&&!battle;
    for(unsigned i=0;idle&&i<46;++i)
        idle=!voices_[i].phase&&!voices_[i].key_on&&!voices_[i].key_off;
    if(idle){std::memset(out,0,frames*2*sizeof(*out));stats_.rendered_frames+=frames;return;}
    // Only a pending transition or a live phase can change a voice. Preserve
    // ascending hardware-channel order, including the core0/core1 boundary.
    // The sequencer can key on another channel at any 480-frame boundary, so
    // rebuild immediately after that original timer event, before its sample.
    unsigned active[46],active_count=0;
    auto rebuild=[&](){active_count=0;for(unsigned i=0;i<46;++i)
        if(voices_[i].phase||voices_[i].key_on||voices_[i].key_off)active[active_count++]=i;};
    rebuild();
    if(active_count>=24){render_all(out,frames,battle);return;}
    auto until_timer=[](uint64_t clock){
        unsigned n=480u-unsigned(clock%480u);
        // The original uint64 sum wraps before modulo. Zero is itself a timer
        // boundary, even if fewer than 480 samples follow the last multiple.
        if(clock>~uint64_t(0)-480u){const unsigned to_wrap=unsigned(uint64_t(0)-clock);if(to_wrap<n)n=to_wrap;}
        return n;
    };
    unsigned timer_remaining=until_timer(stats_.rendered_frames);
    for(size_t f=0;f<frames;++f){
        if(--timer_remaining==0){music_timer();rebuild();timer_remaining=until_timer(stats_.rendered_frames+f+1);}
        int32_t left[2]={0,0},right[2]={0,0};
        if(active_count<24){
            for(unsigned a=0;a<active_count;++a){const unsigned i=active[a];Voice& v=voices_[i];int32_t x=voice_sample(v);left[i/24]+=gain(x,int32_t(v.left)*2);right[i/24]+=gain(x,int32_t(v.right)*2);}
        }else{
            // At high occupancy contiguous traversal is cheaper than the
            // indirection. Inactive calls remain exact no-ops as in FRT3.
            for(unsigned i=0;i<46;++i){Voice& v=voices_[i];int32_t x=voice_sample(v);left[i/24]+=gain(x,int32_t(v.left)*2);right[i/24]+=gain(x,int32_t(v.right)*2);}
        }
        // Original dedicated voices46/47 feed core1 BEFORE its clipping and
        // master stage. Never add BGM to already clipped final UI/XM PCM.
        if(battle){int32_t l=0,r=0;battle->sample(l,r);left[1]+=l;right[1]+=r;}
        // Original LIBSD direct core0→core1 routing, both master0x3fff; no wet mix.
        int32_t l0=gain(gain(clamp16(left[0]),32766),32767),r0=gain(gain(clamp16(right[0]),32766),32767);
        out[f*2]=int16_t(gain(clamp16(clamp16(left[1])+l0),32766));out[f*2+1]=int16_t(gain(clamp16(clamp16(right[1])+r0),32766));
    }stats_.rendered_frames+=frames;
}
PlaybackView Mixer::playback(unsigned slot)const{PlaybackView o={};if(slot>=46)return o;const Playback& p=slots_[slot];const Voice& v=voices_[p.channel];o.allocated=p.allocated;o.audible=v.phase!=0;o.handle=p.handle;o.effect_id=p.effect;o.channel=p.channel;o.pitch=v.pitch;o.left=v.left;o.right=v.right;o.envelope=v.envelope;o.source_block=v.block;o.fifo_read=v.read;o.fifo_write=v.write;return o;}
}}
