#pragma once
#include "ui_audio.hpp"
#include <cstddef>
#include <cstring>
#include <type_traits>

// Private data exchanged only by the matching front end and client in one
// XLaunchXBEEx launch page. No sample pointer, file handle, hardware state,
// account data, or queued UI effect crosses the executable boundary.
namespace eqoa_frontend { namespace ui_audio {
struct SongBridge {
    using Voice=Mixer::Voice;
    static_assert(std::is_standard_layout<Voice>::value && std::is_trivially_copyable<Voice>::value);
    static_assert(std::is_trivially_copyable<Music>::value);
    static constexpr size_t start=offsetof(Voice,key_on);
    static_assert(start==sizeof(const Resource*));
    struct Part {
        unsigned char instrument;
        unsigned char state[sizeof(Voice)-start];
    };
    struct Song {
        uint32_t tag,bytes;
        uint64_t frames;
        Music sequence;
        Part channels[9];
        uint32_t check;
    };
    static_assert(sizeof(Song)<=3000,"Leave space for the launch preferences");
    static constexpr uint32_t version=0x31474e53;
    static uint32_t checksum(const Song& data){
        // Detect a stale or truncated page before decoding it.
        const auto *bytes=reinterpret_cast<const unsigned char*>(&data);
        uint32_t sum=0;
        for(size_t i=0;i<offsetof(Song,check);++i)sum=sum*31u+bytes[i];
        return sum;
    }
    static bool capture(const Mixer& mixer,Song &out){
        std::memset(&out,0,sizeof out);
        if(!mixer.music_.active)return false;
        out.bytes=sizeof out;
        out.frames=mixer.stats_.rendered_frames;
        out.sequence=mixer.music_;
        for(unsigned i=0;i<9;++i){
            const unsigned channel=mixer.music_channels_[i];
            if(channel>=46)return false;
            const auto& v=mixer.voices_[channel];
            auto& part=out.channels[i];
            if(v.sample){
                for(unsigned s=1;s<=9;s++)if(music_resource(s)==v.sample)part.instrument=s;
                if(!part.instrument)return false;
            }
            std::memcpy(part.state,reinterpret_cast<const unsigned char*>(&v)+start,sizeof part.state);
        }
        out.tag=version;
        out.check=checksum(out);
        return true;
    }
    static bool decode(const Part& part,Voice& voice){
        if(part.instrument>9)return false;
        voice.sample=part.instrument?music_resource(part.instrument):nullptr;
        std::memcpy(reinterpret_cast<unsigned char*>(&voice)+start,part.state,sizeof part.state);
        if(voice.offset>24 || voice.offset%4 || voice.fraction>4095 || voice.phase>4 ||
           voice.envelope<0 || voice.envelope>32767 || voice.write-voice.read>32)return false;
        if(!voice.sample)return !voice.phase;
        return voice.block<=voice.sample->byte_count/16 && voice.loop_block<voice.sample->byte_count/16;
    }
    // Call on a fresh mixer with its own 9-channel splash allocation. Leave
    // that normal song start intact if anything in the handoff is invalid.
    static bool restore(Mixer& mixer,const Song& data){
        if(!mixer.music_.active || data.tag!=version || data.bytes!=sizeof data ||
           data.check!=checksum(data))return false;
        const auto& seq=data.sequence;
        if(!seq.active || seq.order>=5 || seq.row< -1 || seq.row>=64 || seq.volume>255 ||
           seq.tick_index>5 || seq.timer_accumulator>=250 || seq.pan>255 || seq.pitch!=4096)return false;
        for(unsigned i=0;i<9;++i){
            Voice check{};
            if(seq.channels[i].instrument>9 || mixer.music_channels_[i]>=46 ||
               !decode(data.channels[i],check))return false;
        }
        mixer.music_=seq;
        mixer.stats_.rendered_frames=data.frames;
        for(unsigned i=0;i<9;++i)decode(data.channels[i],mixer.voices_[mixer.music_channels_[i]]);
        return true;
    }
};
}}
