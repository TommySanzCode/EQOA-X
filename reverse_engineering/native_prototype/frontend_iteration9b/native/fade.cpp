#include "fade.hpp"
namespace eqoa_frontend {
void fade_initialize(Fade&f,float initial,std::int64_t now){f.value=initial;f.target=0;f.rate=0;f.last_time=now;}
void fade_set(Fade&f,float target,float seconds){
    if(seconds!=0){f.target=target;volatile float difference=target-f.value;volatile float rate=difference/seconds;f.rate=rate;}
    else {f.rate=0;f.value=target;f.target=target;}
}
float fade_advance(Fade&f,std::int64_t now){
    volatile float delta=static_cast<float>(now-f.last_time);f.last_time=now;
    volatile float change=f.rate*delta;volatile float scaled=change*0.001f;
    volatile float current=f.value+scaled;f.value=current;
    if(f.rate>0){if(f.target<=f.value)f.value=f.target;}
    else if(!(f.target<=f.value))f.value=f.target;
    return f.value;
}
}
