#include "draw.hpp"
#include <cstring>
namespace eqoa::ntgui_text_draw {
namespace {
bool finite(float value){uint32_t word;std::memcpy(&word,&value,4);return (word&0x7f800000)!=0x7f800000;}
bool scale_ok(float value){return finite(value)&&value>=0&&value<=4;}
bool span(const void*p,size_t n){return p&&n&&uintptr_t(p)<=UINTPTR_MAX-n;}
bool overlap(const void*a,size_t an,const void*b,size_t bn){return uintptr_t(a)<uintptr_t(b)+bn&&uintptr_t(b)<uintptr_t(a)+an;}
bool state_ok(const State&s){return scale_ok(s.cached_scale)&&scale_ok(s.effective_scale)&&s.cached_spacing>=-65536&&s.cached_spacing<=65536&&s.pixel_spacing>=-4096&&s.pixel_spacing<=4096;}
void update(State&s,float scale,int32_t spacing,bool draw){
    if(s.cached_scale!=scale){s.cached_scale=scale;s.effective_scale=scale;}
    if(s.cached_spacing!=spacing){s.cached_spacing=spacing;s.pixel_spacing=draw?(spacing>>4):(spacing/16);}
}
}
Status prepare(State& state,Bytes text,const Request& request,Plan& output){
    if(!text.data)return text.size?Status::InvalidOwnedInput:Status::NoDraw;
    if(!span(text.data,text.size)||text.size>4096)return Status::InvalidOwnedInput;
    if(overlap(&state,sizeof state,text.data,text.size)||overlap(&output,sizeof output,text.data,text.size)||overlap(&state,sizeof state,&output,sizeof output)||overlap(&output,sizeof output,&request,sizeof request)||overlap(&state,sizeof state,&request,sizeof request))return Status::InvalidOwnedInput;
    if(!text.data[0])return Status::NoDraw;
    if(!state_ok(state))return Status::UnsupportedState;
    if(!scale_ok(request.scale)||request.spacing< -65536||request.spacing>65536||request.x< -1048576||request.x>1048576||request.y< -1048576||request.y>1048576)return Status::UnsupportedRequest;
    if(request.begin>=text.size)return Status::InvalidOwnedInput;
    const bool cut=request.count&&request.count!=0x7ffffffe&&request.count!=0x7fffffff;
    if(request.count>0x7fffffff)return Status::UnsupportedRequest;
    const uint64_t stop=uint64_t(request.begin)+request.count;
    if(cut&&stop>=text.size)return Status::InvalidOwnedInput;
    const size_t cap=cut?size_t(stop):text.size;
    size_t end=request.begin;
    while(end<cap&&text.data[end])++end;
    // The virtual NUL is owned at stop for a cut; without a cut a physical
    // terminator must exist within the borrowed source.
    if(!cut&&end==cap)return Status::InvalidOwnedInput;
    State next=state;update(next,request.scale,request.spacing,true);
    next.x=request.x>>4;next.y=(request.y-32)>>4;
    Plan plan;plan.data=text.data+request.begin;plan.bytes=uint32_t(end-request.begin);
    plan.scale=next.effective_scale;plan.pixel_spacing=next.pixel_spacing;plan.x=next.x;plan.y=next.y;
    state=next;output=plan;return Status::Ok;
}
Status measure(State& state,Bytes font,Bytes text,float scale,int32_t spacing,ntgui_text::Measure& output){
    if(!span(font.data,font.size)||!span(text.data,text.size)||font.size>0x7fffffff||text.size>4096)return Status::InvalidOwnedInput;
    if(overlap(&state,sizeof state,font.data,font.size)||overlap(&state,sizeof state,text.data,text.size)||overlap(&state,sizeof state,&output,sizeof output)||overlap(&output,sizeof output,font.data,font.size)||overlap(&output,sizeof output,text.data,text.size))return Status::InvalidOwnedInput;
    if(!state_ok(state))return Status::UnsupportedState;
    if(!scale_ok(scale)||spacing< -65536||spacing>65536)return Status::UnsupportedRequest;
    State next=state;update(next,scale,spacing,false);ntgui_text::Measure result;
    const auto status=ntgui_text::measure(font,text,next.effective_scale,next.pixel_spacing*16,result);
    if(status!=ntgui_text::Status::Ok)return Status::MeasurementBoundary;
    state=next;output=result;return Status::Ok;
}
}
