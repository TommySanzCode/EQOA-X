#include "ui_music.hpp"
#include "ui_music_data.hpp"
#include <cstring>
namespace eqoa_frontend { namespace ui_audio {
const Resource* music_resource(unsigned n){return n>=1&&n<=9?&music_resources[n-1]:0;}
void Music::reset_song(){tick_index=5;order=0;row=-1;std::memset(channels,0,sizeof(channels));}
void Music::start(unsigned gain,unsigned pan_value){std::memset(this,0,sizeof(*this));active=true;volume=gain;pan=pan_value;pitch=4096;reset_song();}
bool Music::timer(MusicChange out[9]){std::memset(out,0,sizeof(MusicChange)*9);if(!active)return false;timer_accumulator+=(63*pitch)>>12;if(timer_accumulator<250)return false;timer_accumulator-=250;tick(out);return true;}
void Music::tick(MusicChange out[9]){
    std::memset(out,0,sizeof(MusicChange)*9);if(!active)return;++ticks;
    ++tick_index;bool newrow=tick_index>=5;
    if(newrow){tick_index=0;++row;if(row==64){row=0;++order;if(order==5){++loops;reset_song();return;}}}
    for(unsigned ch=0;ch<9;++ch){MusicChannel& c=channels[ch];
        const uint8_t* e=music_events[order*64+unsigned(row<0?0:row)][ch];
        if(newrow){
            if(e[0]==97){c.gate=false;c.previous_gate=true;c.volume=0;}
            else {
                if(e[0]){c.fade=32767;c.note=e[0]-1;c.gate=true;c.previous_gate=false;}
                if(e[1]){c.instrument=e[1];const SampleSettings& s=sample_settings[c.instrument-1];c.volume=s.volume;c.pan=s.pan;}
                if(e[0]&&c.instrument){const SampleSettings& s=sample_settings[c.instrument-1];c.period=(7680-s.fine_tune/2)-(c.note+s.relative_note)*64;}
            }
        }
        // Original direct-volume effect applies only tick0. E8x is a source no-op.
        if(tick_index==0&&e[2]>=0x10&&e[2]<=0x50)c.volume=e[2]-0x10;
        if(e[3]==8)c.pan=e[4];
        bool restart=c.gate&&!c.previous_gate&&c.instrument;
        if(restart)established[ch]=true;
        if(!established[ch]){c.previous_gate=c.gate;continue;}
        int p=c.pan;if(p<0)p=0;if(p>255)p=255;int distance=p-128;if(distance<0)distance=-distance;
        p+=(int(pan)-128)*(128-distance)/128; // C++ truncation matches source bias.
        int amplitude=((c.volume*255)>>6);amplitude=(amplitude*c.fade)/32767;
        int left=((((255-p)*amplitude)>>8)*int(volume))>>10;
        int right=(((amplitude*p)>>8)*int(volume))>>10;
        uint32_t hz=linear_frequency[unsigned(c.period)%768]>>(unsigned(c.period)/768&31);
        // Both original operations use signed32 arithmetic, including the
        // period0 writes after repeat reset. Make wrapping explicit, without UB.
        uint32_t product=hz*pitch;
        int64_t signed_product=product<0x80000000u?int64_t(product):int64_t(product)-0x100000000ll;
        int32_t rate=signed_product>=0?int32_t(signed_product/4096):-int32_t((-signed_product+4095)/4096);
        uint32_t shifted=uint32_t(rate)<<12;
        int64_t signed_shifted=shifted<0x80000000u?int64_t(shifted):int64_t(shifted)-0x100000000ll;
        int32_t voice_pitch=int32_t(signed_shifted/48000);
        out[ch]={true,restart,c.instrument,uint16_t(voice_pitch),uint16_t((left&1023)<<6),uint16_t((right&1023)<<6)};
        c.previous_gate=c.gate;
    }
}
}}
