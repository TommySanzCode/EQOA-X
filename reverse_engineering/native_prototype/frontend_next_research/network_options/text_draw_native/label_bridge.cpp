#include "label.hpp"
#include <cstring>
using namespace eqoa::ntgui_text_draw;
extern "C" __declspec(dllexport) uint32_t native_labels(const Label*label,uint32_t limited,uint32_t*out){
    Batch batch;const auto status=label_requests(*label,limited!=0,batch);
    if(status==Status::Ok){out[0]=batch.count;for(uint32_t i=0;i<batch.count;++i){const auto&v=batch.calls[i];auto*p=out+1+7*i;std::memcpy(p,&v.request.scale,4);p[1]=v.request.x;p[2]=v.request.y;p[3]=v.request.spacing;p[4]=v.request.begin;p[5]=v.request.count;p[6]=uint32_t(v.buffer);}}
    return uint32_t(status);
}
extern "C" __declspec(dllexport) uint32_t label_alias_boundary(){
    alignas(Batch) uint8_t raw[sizeof(Batch)+sizeof(Label)];std::memset(raw,0x5a,sizeof raw);uint8_t before[sizeof raw];std::memcpy(before,raw,sizeof raw);
    // No overlapping object is accessed before the address-only rejection.
    auto& label=*reinterpret_cast<Label*>(raw);auto& batch=*reinterpret_cast<Batch*>(raw);
    const auto status=label_requests(label,true,batch);
    return status==Status::InvalidOwnedInput&&std::memcmp(before,raw,sizeof raw)==0;
}
