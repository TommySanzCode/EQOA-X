#include "nominal_timer.hpp"
#include <windows.h>
#include <limits>

namespace eqoa_frontend { namespace nominal_timer {
namespace {
constexpr auto maximum=std::numeric_limits<std::uint64_t>::max();
// Exact unsigned 64x14-bit multiplication; each partial product fits64.
void multiply_12288(std::uint64_t value,std::uint64_t& high,std::uint64_t& low){
    const auto lower=(value&0xffffffffu)*12288u;
    const auto upper=(value>>32)*12288u;
    low=lower+(upper<<32);high=(upper>>32)+(low<lower?1u:0u);
}
// Divide a two-word numerator by a64-bit denominator. The high<denominator
// precondition proves the quotient fits64. Explicit carry handles a remainder
// shift across bit63 without a wider compiler/runtime integer type.
bool divide(std::uint64_t high,std::uint64_t low,std::uint64_t denominator,std::uint64_t& quotient){
    if(!denominator||high>=denominator)return false;
    std::uint64_t remainder=high;quotient=0;
    for(int bit=63;bit>=0;--bit){
        const bool carry=(remainder>>63)!=0;
        remainder=(remainder<<1)|((low>>bit)&1u);
        if(carry||remainder>=denominator){remainder-=denominator;quotient|=std::uint64_t(1)<<bit;}
    }
    return true;
}
}
bool convert(std::uint64_t elapsed,std::uint64_t frequency,std::uint64_t& output){
    if(!frequency||frequency>maximum/25u)return false;
    std::uint64_t high,low,interrupts;
    multiply_12288(elapsed,high,low);
    if(!divide(high,low,frequency*25u,interrupts))return false;
    output=interrupts*std::uint64_t(2); // intentional original-domain wrap
    return true;
}
Platform native_platform(){return {
    [](std::int64_t* out,void*){LARGE_INTEGER q{};if(!QueryPerformanceFrequency(&q))return false;*out=q.QuadPart;return true;},
    [](std::int64_t* out,void*){LARGE_INTEGER q{};if(!QueryPerformanceCounter(&q))return false;*out=q.QuadPart;return true;},nullptr};}
bool Timer::start(){
    report_={};
    if(!platform_.frequency||!platform_.counter){report_.boundary=Boundary::MissingPlatform;return false;}
    std::int64_t frequency=0,counter=0;
    if(!platform_.frequency(&frequency,platform_.context)){report_.boundary=Boundary::FrequencyQueryFailed;return false;}
    if(frequency<=0||std::uint64_t(frequency)>maximum/25u){report_.boundary=Boundary::InvalidFrequency;return false;}
    if(!platform_.counter(&counter,platform_.context)){report_.boundary=Boundary::CounterQueryFailed;return false;}
    if(counter<0){report_.boundary=Boundary::NegativeCounter;return false;}
    report_.frequency=std::uint64_t(frequency);report_.epoch=report_.last_counter=std::uint64_t(counter);
    report_.last_time=0;report_.started=true;report_.boundary=Boundary::None;return true;
}
bool Timer::read(std::uint64_t& output){
    if(!report_.started)return false;
    std::int64_t current=0;
    if(!platform_.counter(&current,platform_.context)){report_.boundary=Boundary::CounterQueryFailed;return false;}
    if(current<0){report_.boundary=Boundary::NegativeCounter;return false;}
    const auto counter=std::uint64_t(current);
    if(counter<report_.last_counter){report_.boundary=Boundary::CounterWentBackwards;return false;}
    std::uint64_t time=0;
    if(!convert(counter-report_.epoch,report_.frequency,time)){report_.boundary=Boundary::ArithmeticOverflow;return false;}
    report_.last_counter=counter;report_.last_time=time;report_.boundary=Boundary::None;output=time;return true;
}
}}
