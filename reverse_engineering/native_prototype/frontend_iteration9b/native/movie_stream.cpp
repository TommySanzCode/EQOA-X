#include "movie_stream.hpp"
#include <algorithm>
#include <cstring>
namespace eqoa_movie {
bool Stream::fail(const char*s){error_=s;return false;}
bool Stream::open(const ReadCallback& reader){
    if(open_||!reader.read)return false;
    close();reader_=reader;
    if(!decoder_.open()){error_=decoder_.error();return false;}
    open_=true;return true;
}
void Stream::close(){
    decoder_.close();reader_={};stats_={};frame_={};audio_offset_=audio_left_=0;
    header_bytes_=block_bytes_=audio_data_bytes_=0;audio_header_={};audio_head_=audio_count_=0;
    video_head_=video_bytes_=video_packet_head_=video_packet_count_=0;pending_video_={};have_pending_video_=program_end_=false;
    open_=pending_frame_=finishing_=ended_=false;error_="";
}
bool Stream::consume_frame(){if(!pending_frame_)return false;pending_frame_=false;frame_={};return true;}
unsigned Stream::audio_peek(const std::int16_t*& out)const{
    out=audio_count_?pcm_+audio_head_*2:nullptr;
    return std::min(audio_count_,audio_capacity-audio_head_);
}
bool Stream::audio_consume(unsigned frames){
    if(frames>audio_count_)return false;
    audio_head_=(audio_head_+frames)%audio_capacity;audio_count_-=frames;return true;
}
bool Stream::read_packet(){
    std::size_t have=0,want=4;
    auto read_to=[&](std::size_t size){
        while(have<size){const unsigned request=unsigned(size-have);const int got=reader_.read(reader_.context,packet_+have,request);
            if(got<0)return fail("movie read failed");
            if(got==0)return fail("truncated movie before program end");
            if(unsigned(got)>request)return fail("movie reader exceeded request");
            have+=unsigned(got);stats_.bytes+=unsigned(got);
        }return true;
    };
    if(!read_to(want))return false;
    if(packet_[0]||packet_[1]||packet_[2]!=1)return fail("invalid program packet prefix");
    if(packet_[3]==0xba){
        if(!read_to(14))return false;
        want=14+(packet_[13]&7);
    }else if(packet_[3]!=0xb9){
        if(!read_to(6))return false;
        want=6+(unsigned(packet_[4])<<8)+packet_[5];
    }
    if(want>sizeof(packet_)||!read_to(want))return fail("invalid or truncated program packet");
    Packet p;
    if(parse_packet(packet_,have,p)!=Parse::Ready||p.bytes!=have)return fail("unsupported or malformed program packet");
    ++stats_.packets;
    if(p.stream==0xe0){
        if(p.payload_bytes>sizeof(feed_))return fail("compressed packet exceeds decoder input capacity");
        pending_video_=p;have_pending_video_=true;
    }else if(p.stream==0xbd){audio_offset_=p.payload_offset;audio_left_=p.payload_bytes;}
    else if(p.stream==0xb9){
        if(header_bytes_!=sizeof(header_)||block_bytes_||audio_data_bytes_!=audio_header_.data_bytes)return fail("incomplete original PCM stream");
        program_end_=true;
    }
    return true;
}
bool Stream::enqueue_video(){
    if(!have_pending_video_)return true;
    const auto&p=pending_video_;
    if(p.payload_bytes>video_capacity-video_bytes_||video_packet_count_==video_packet_capacity)return false;
    const unsigned tail=(video_head_+video_bytes_)%video_capacity;
    const unsigned first=std::min(unsigned(p.payload_bytes),video_capacity-tail);
    std::memcpy(video_+tail,packet_+p.payload_offset,first);
    std::memcpy(video_,packet_+p.payload_offset+first,p.payload_bytes-first);
    video_packets_[(video_packet_head_+video_packet_count_)%video_packet_capacity]={unsigned(p.payload_bytes),p.has_pts,p.pts90k};
    video_bytes_+=unsigned(p.payload_bytes);++video_packet_count_;have_pending_video_=false;return true;
}
bool Stream::feed_video(){
    if(!video_packet_count_)return false;
    const auto&p=video_packets_[video_packet_head_];
    const unsigned first=std::min(p.bytes,video_capacity-video_head_);
    std::memcpy(feed_,video_+video_head_,first);std::memcpy(feed_+first,video_,p.bytes-first);
    if(!decoder_.feed(feed_,p.bytes,p.has_pts,p.pts))return fail("queued video feed rejected");
    video_head_=(video_head_+p.bytes)%video_capacity;video_bytes_-=p.bytes;
    video_packet_head_=(video_packet_head_+1)%video_packet_capacity;--video_packet_count_;return true;
}
StreamResult Stream::consume_audio(){
    while(audio_left_){
        if(header_bytes_<sizeof(header_)){
            const auto n=std::min(audio_left_,sizeof(header_)-header_bytes_);
            std::memcpy(header_+header_bytes_,packet_+audio_offset_,n);header_bytes_+=unsigned(n);audio_offset_+=n;audio_left_-=n;
            if(header_bytes_==sizeof(header_)&&parse_audio_header(header_,sizeof(header_),audio_header_)!=Parse::Ready){fail("unsupported original PCM header");return StreamResult::Error;}
            continue;
        }
        if(audio_data_bytes_>=audio_header_.data_bytes){fail("PCM payload exceeds original ADS size");return StreamResult::Error;}
        if(audio_count_>audio_capacity-256)return StreamResult::AudioFull;
        const auto n=std::min(audio_left_,sizeof(block_)-block_bytes_);
        if(n>audio_header_.data_bytes-audio_data_bytes_){fail("PCM block exceeds original ADS size");return StreamResult::Error;}
        std::memcpy(block_+block_bytes_,packet_+audio_offset_,n);block_bytes_+=unsigned(n);audio_data_bytes_+=unsigned(n);audio_offset_+=n;audio_left_-=n;
        if(block_bytes_==sizeof(block_)){
            // Original little-endian16-bit block order; no gain/resampling.
            for(unsigned i=0;i<256;++i){
                const unsigned to=(audio_head_+audio_count_+i)%audio_capacity;
                const unsigned left=unsigned(block_[i*2])|(unsigned(block_[i*2+1])<<8);
                const unsigned right=unsigned(block_[512+i*2])|(unsigned(block_[513+i*2])<<8);
                pcm_[to*2]=std::int16_t(left>=32768?int(left)-65536:int(left));
                pcm_[to*2+1]=std::int16_t(right>=32768?int(right)-65536:int(right));
            }
            audio_count_+=256;stats_.audio_frames_produced+=256;block_bytes_=0;
        }
    }
    return StreamResult::Progress;
}
StreamResult Stream::prefetch(unsigned budget){
    if(!open_){fail("movie stream is closed");return StreamResult::Error;}
    if(*error_)return StreamResult::Error;
    for(unsigned used=0;used<budget;++used){
        if(audio_left_){const auto result=consume_audio();if(result!=StreamResult::Progress)return result;}
        if(have_pending_video_&&!enqueue_video())return StreamResult::Progress;
        if(program_end_)return StreamResult::Progress;
        if(!read_packet())return StreamResult::Error;
    }
    return StreamResult::Progress;
}
StreamResult Stream::step(unsigned budget){
    if(!open_){fail("movie stream is closed");return StreamResult::Error;}
    if(*error_)return StreamResult::Error;
    if(pending_frame_)return StreamResult::Frame;
    if(ended_)return StreamResult::End;
    for(unsigned used=0;used<budget;++used){
        const auto result=decoder_.next(frame_);
        if(result==Decode::Frame){pending_frame_=true;++stats_.decoded_frames;return StreamResult::Frame;}
        if(result==Decode::Error){fail(decoder_.error());return StreamResult::Error;}
        if(result==Decode::End){ended_=true;return StreamResult::End;}
        if(finishing_){fail("unexpected input after video end");return StreamResult::Error;}
        if(video_packet_count_){if(!feed_video())return StreamResult::Error;continue;}
        // A queued compressed packet can proceed even if the audio ring is
        // full. Only a read requiring additional PCM space yields backpressure.
        if(have_pending_video_){if(!enqueue_video()){fail("empty video ring cannot accept pending packet");return StreamResult::Error;}continue;}
        if(program_end_){if(!decoder_.finish()){fail("video drain rejected");return StreamResult::Error;}finishing_=true;continue;}
        const auto demux=prefetch(1);if(demux!=StreamResult::Progress)return demux;
    }
    return StreamResult::Progress;
}
}
