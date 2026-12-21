#include "stream.hpp"
#include <cstring>
#include <limits>

namespace eqoa::network_glyph_stream {
static bool overlap(const void* a,size_t an,const void* b,size_t bn) {
    if(!an||!bn)return false;
    const uintptr_t x=reinterpret_cast<uintptr_t>(a),y=reinterpret_cast<uintptr_t>(b);
    return x<=y?y-x<an:x-y<bn;
}
static bool finite(float f){return (geo::bits(f)&0x7f800000u)!=0x7f800000u;}
static float read_float(const uint8_t* p){float f;std::memcpy(&f,p,4);return f;}
static bool valid_context(const Context& context){
    for(const auto* matrix:{&context.glyph,&context.projection})for(const auto& col:matrix->column)for(float f:col.v)if(!finite(f))return false;
    for(float f:context.position.v)if(!finite(f))return false;
    for(float f:context.color.v)if(!finite(f))return false;
    return finite(context.extra_advance);
}
Fault Stream::fail(Fault f){if(state_.fault==Fault::None)state_.fault=f;return state_.fault;}
Fault Stream::bind(font::Bytes bytes,const Context& context,Scratch scratch) {
    if(active_)return fail(Fault::Reentrant);
    if(bound_)return Fault::AlreadyBound;
    if(!bytes.data||!scratch.data||scratch.bytes<8192||scratch.bytes>std::numeric_limits<uint32_t>::max()||bytes.size>std::numeric_limits<uint32_t>::max()||
       overlap(bytes.data,bytes.size,this,sizeof *this)||overlap(&context,sizeof context,this,sizeof *this)||
       overlap(bytes.data,bytes.size,&context,sizeof context)||overlap(scratch.data,scratch.bytes,this,sizeof *this)||
       overlap(scratch.data,scratch.bytes,bytes.data,bytes.size)||overlap(scratch.data,scratch.bytes,&context,sizeof context))return Fault::InvalidInput;
    if(!valid_context(context))return Fault::InvalidGeometry;
    font::Glyph glyph;font::Collection collection(bytes);const auto status=collection.lookup(32,glyph);
    if(status!=font::Status::Ok&&status!=font::Status::Missing)return Fault::InvalidFont;
    font_=bytes;context_=context;state_.position=context.position;scratch_=scratch;bound_=true;return Fault::None;
}
Fault Stream::configure(const Context& context){
    if(active_)return fail(Fault::Reentrant);
    if(!bound_)return Fault::NotBound;
    if(state_.fault!=Fault::None)return state_.fault;
    if(overlap(&context,sizeof context,this,sizeof *this)||overlap(&context,sizeof context,font_.data,font_.size)||overlap(&context,sizeof context,text_.data,text_.size)||overlap(&context,sizeof context,scratch_.data,scratch_.bytes))return Fault::InvalidInput;
    if(!valid_context(context))return Fault::InvalidGeometry;
    context_=context;state_.position=context.position;return Fault::None;
}
Fault Stream::validate_text(font::Bytes text)const {
    if(!text.data||!text.size||text.size>4096||overlap(text.data,text.size,this,sizeof *this)||
       overlap(text.data,text.size,font_.data,font_.size)||overlap(text.data,text.size,scratch_.data,scratch_.bytes)||text.data[text.size-1]!=0)return Fault::InvalidInput;
    size_t cursor=0;
    for(;;){
        font::CursorResult next;const auto status=font::next_utf8(text,cursor,next);
        if(status==font::Status::End||status==font::Status::Malformed)return Fault::None;
        if(status!=font::Status::Ok)return Fault::InvalidInput;
        if(next.code<32)return Fault::UnsupportedControl;
        cursor=next.cursor;
    }
}
Fault Stream::snapshot(Snapshot& out)const {
    if(overlap(&out,sizeof out,this,sizeof *this)||overlap(&out,sizeof out,font_.data,font_.size)||overlap(&out,sizeof out,text_.data,text_.size)||overlap(&out,sizeof out,scratch_.data,scratch_.bytes))return Fault::InvalidInput;
    out=state_;return Fault::None;
}
bool Stream::emit(Event& event) {
    // False is an authored sticky boundary: an external backend may already
    // have emitted some commands. Neither cache effects nor backend effects
    // are rolled back or reported as completed.
    if(!sink_.emit(sink_.context,event)){fail(Fault::SinkFailure);return false;}
    if(state_.fault!=Fault::None)return false;
    state_.used_qwords+=event.qwords;return true;
}
unsigned Stream::choose(uint32_t code) {
    unsigned selected=state_.order[0],index=0;int candidate=-1;
    if(state_.rows[selected].code!=code)for(unsigned i=0;i<3;++i){
        selected=state_.order[i];index=i;const Row& r=state_.rows[selected];
        if(r.code==code)break;
        if(r.slot!=-1)candidate=int(selected);
        if(r.code==0)break;
    }
    Row& row=state_.rows[selected];
    if(index){
        for(unsigned i=index;i;i--)state_.order[i]=state_.order[i-1];
        state_.order[0]=selected;
        if(row.slot==-1&&candidate>=0&&unsigned(candidate)!=selected){row.slot=state_.rows[candidate].slot;row.uploaded=0;state_.rows[candidate].slot=-1;state_.rows[candidate].uploaded=0;}
    }
    return selected;
}
int Stream::glyph(uint32_t code) {
    const unsigned selected=choose(code);Row& row=state_.rows[selected];font::Collection collection(font_);font::Glyph g;
    if(row.code!=code){
        row.code=code;row.uploaded=0;const auto status=collection.lookup(int32_t(code),g);
        if(status==font::Status::Missing)row.face=0;
        else if(status!=font::Status::Ok){fail(Fault::InvalidFont);return -1;}
        else {row.face=g.face;row.bitmap=g.bitmap;row.metrics=g.metrics_offset;}
    }
    if(!row.face)return -2;
    if(!g.owner&&collection.lookup(int32_t(code),g)!=font::Status::Ok){fail(Fault::InvalidFont);return -1;}
    font::Cell cell;
    if(collection.cell_layout(g,cell)!=font::Status::Ok||cell.width>128||cell.height>128||cell.bytes>8192){fail(Fault::UnsupportedFace);return -1;}
    Event event;event.code=code;event.record=selected;event.face=g.face;
    auto remaining=[&](){return capacity_-state_.used_qwords;};
    if(!row.uploaded){
        if(g.face!=state_.current_face){
            if(state_.layout[0]!=20||state_.layout[1]!=cell.width||state_.layout[2]!=cell.height){
                const uint16_t layout[8]{20,uint16_t(cell.width),uint16_t(cell.height),uint16_t((128/cell.width)*(128/cell.height)),128,128,7,7};
                std::memcpy(state_.layout,layout,sizeof layout);
                for(unsigned i=0;i<3;++i){Row& r=state_.rows[state_.order[i]];r.uploaded=0;r.slot=i<layout[3]?int32_t(i):-1;}
                state_.material_pending=1;
            }
            if(remaining()<8)return -1;
            if(g.palette>font_.size||font_.size-g.palette<64){fail(Fault::InvalidFont);return -1;}
            state_.material_pending=1;event.kind=Kind::Palette;event.qwords=8;event.slot=uint32_t(row.slot);
            event.bytes=font_.data+g.palette;event.byte_count=64;
            if(!emit(event))return -1;
            state_.current_face=g.face;
        }
        const uint32_t qwords=uint32_t((cell.bytes+15)/16)+9;
        if(remaining()<qwords)return -1;
        font::Cell actual;
        if(collection.upload_cell(g,scratch_.data,scratch_.bytes,actual)!=font::Status::Ok){fail(Fault::InvalidFont);return -1;}
        event.kind=Kind::Upload;event.qwords=qwords;event.slot=uint32_t(row.slot);event.bytes=scratch_.data;event.byte_count=actual.bytes;
        event.cell_width=uint16_t(actual.width);event.cell_height=uint16_t(actual.height);
        if(!emit(event))return -1;
        row.uploaded=1;
    }
    if(state_.material_pending){
        if(remaining()<4)return -1;
        event.kind=Kind::Material;event.qwords=4;event.slot=uint32_t(row.slot);event.bytes=nullptr;event.byte_count=0;
        event.tex1=geo::Material::tex1;event.tex0=geo::Material::tex0(0x8c100,0x8c000,128,20,7,7);
        if(!emit(event))return -1;
        state_.material_pending=0;
    }
    if(remaining()<40)return -1;
    geo::Input input;std::memcpy(input.metric,g.metrics,sizeof input.metric);
    input.width=uint16_t(g.width);input.height=uint16_t(g.height);input.cell_width=state_.layout[1];input.cell_height=state_.layout[2];
    input.atlas_width=128;input.tw=7;input.th=7;input.slot=uint16_t(row.slot);
    input.face_x=read_float(font_.data+g.face+0x14);input.face_y=read_float(font_.data+g.face+0x18);
    input.glyph=context_.glyph;input.projection=context_.projection;input.position=state_.position;input.color=context_.color;
    input.advance_override=context_.advance_override;input.extra_advance=context_.extra_advance;
    geo::Output output;if(!geo::geometry(input,output)){fail(Fault::InvalidGeometry);return -1;}
    event.kind=Kind::Geometry;event.qwords=40;event.slot=uint32_t(row.slot);event.bytes=nullptr;event.byte_count=0;event.geometry=&output;
    if(!emit(event))return -1;
    state_.position=output.position;return 0;
}
Result Stream::draw(font::Bytes text,uint32_t capacity,const Sink& sink,bool resume) {
    if(active_)return {-1,fail(Fault::Reentrant),state_.used_qwords,state_.cursor};
    if(!bound_)return {-1,Fault::NotBound,0,0};
    if(state_.fault!=Fault::None)return {-1,state_.fault,state_.used_qwords,state_.cursor};
    if(capacity>4096||overlap(&sink,sizeof sink,this,sizeof *this)||overlap(&sink,sizeof sink,font_.data,font_.size)||overlap(&sink,sizeof sink,text.data,text.size)||overlap(&sink,sizeof sink,scratch_.data,scratch_.bytes)||!sink.emit)return {-1,Fault::InvalidInput,state_.used_qwords,state_.cursor};
    const Fault valid=validate_text(text);if(valid!=Fault::None)return {-1,valid,state_.used_qwords,state_.cursor};
    if(resume&&(text.data!=text_.data||text.size!=text_.size))return {-1,Fault::ResumeMismatch,state_.used_qwords,state_.cursor};
    if(!resume){text_=text;state_.cursor=0;state_.material_pending=1;}
    capacity_=capacity;sink_=sink;state_.used_qwords=0;active_=true;int32_t result=-1;
    for(;;){
        font::CursorResult next;const auto status=font::next_utf8(text_,state_.cursor,next);
        if(status==font::Status::End||status==font::Status::Malformed){state_.cursor=next.cursor;result=0;break;}
        if(status!=font::Status::Ok){fail(Fault::InvalidInput);break;}
        state_.cursor=next.cursor;const uint32_t code=uint32_t(next.code);
        if(code==0xfeff||code==0xfffe||code==0xffff)continue;
        int answer=glyph(code);if(answer==-2)answer=glyph(0xd818);
        if(state_.fault!=Fault::None){result=-1;break;}
        if(answer==-1){font::CursorResult prior;if(font::rewind_utf8(text_,state_.cursor,prior)!=font::Status::Ok){fail(Fault::InvalidInput);result=-1;}else state_.cursor=prior.cursor;break;}
        result=1;
    }
    active_=false;sink_={};return {result,state_.fault,state_.used_qwords,state_.cursor};
}
}
