#include "movie_decoder.hpp"
#include <cstring>
extern "C" {
#include "../movie_source/decoder_vendor/libmpeg2-0.5.1/include/mpeg2.h"
}
namespace eqoa_movie {
bool Decoder::open(){
    if(decoder_)return false;
    mpeg2_accel(0);decoder_=mpeg2_init();need_input_=true;finishing_=finished_=false;
    error_=decoder_?"":"decoder allocation failed";return decoder_!=nullptr;
}
void Decoder::close(){if(decoder_)mpeg2_close(decoder_);decoder_=nullptr;need_input_=true;finishing_=finished_=false;}
bool Decoder::feed(const std::uint8_t* bytes,std::size_t size,bool has_pts,std::uint64_t pts){
    if(!wants_input()||!bytes||!size||size>sizeof(input_)||(has_pts&&pts>0x1ffffffffull))return false;
    std::memcpy(input_,bytes,size);
    if(has_pts)mpeg2_tag_picture(decoder_,std::uint32_t(pts),std::uint32_t(pts>>32));
    mpeg2_buffer(decoder_,input_,input_+size);need_input_=false;return true;
}
bool Decoder::finish(){
    if(!wants_input())return false;
    const std::uint8_t end[4]={0,0,1,0xb7};
    if(!feed(end,sizeof(end)))return false;
    finishing_=true;return true;
}
Decode Decoder::next(YuvFrame& out){
    if(!decoder_){error_="decoder is closed";return Decode::Error;}
    if(*error_)return Decode::Error;
    if(finished_)return Decode::End;
    if(need_input_)return Decode::NeedInput;
    const auto*info=mpeg2_info(decoder_);
    for(unsigned transitions=0;transitions<256;++transitions){
        const auto state=mpeg2_parse(decoder_);
        if(state==STATE_BUFFER){need_input_=true;if(finishing_){finished_=true;return Decode::End;}return Decode::NeedInput;}
        if(state==STATE_SEQUENCE||state==STATE_SEQUENCE_REPEATED||state==STATE_SEQUENCE_MODIFIED){
            const auto*s=info->sequence;
            if(!s||s->width!=640||s->height!=448||s->picture_width!=640||s->picture_height!=448||s->chroma_width!=320||s->chroma_height!=224||!(s->flags&SEQ_FLAG_MPEG2)){
                error_="sequence differs from original640x448 MPEG2/420";return Decode::Error;
            }
        }
        if(state==STATE_INVALID){error_="invalid MPEG2 sequence";return Decode::Error;}
        if(state==STATE_SLICE||state==STATE_END||state==STATE_INVALID_END){
            if(info->display_fbuf){
                const auto*s=info->sequence;const auto*p=info->display_picture;
                if(!s||!p){error_="decoder omitted frame metadata";return Decode::Error;}
                YuvFrame frame;for(unsigned i=0;i<3;++i)frame.planes[i]=info->display_fbuf->buf[i];
                frame.width=s->width;frame.height=s->height;frame.chroma_width=s->chroma_width;frame.chroma_height=s->chroma_height;
                frame.period27m=s->frame_period;frame.flags=p->flags;frame.fields=p->nb_fields;
                frame.has_pts=(p->flags&PIC_FLAG_TAGS)!=0;frame.pts90k=std::uint64_t(p->tag)|(std::uint64_t(p->tag2)<<32);
                out=frame;return Decode::Frame;
            }
        }
    }
    error_="decoder exceeded bounded progress budget";return Decode::Error;
}
}
