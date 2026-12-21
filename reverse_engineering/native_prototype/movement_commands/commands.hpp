#ifndef EQOA_MOVEMENT_COMMANDS_HPP
#define EQOA_MOVEMENT_COMMANDS_HPP
#include "../movement_commit/movement_commit.hpp"
#include <cmath>

namespace eqoa_movement_commands {
using eqoa_movement_commit::WalkWords;
enum class Command : unsigned { Walk, Run, Move, SwimUp, TurnLeft, PitchDown, SetTargetHeading };
enum class Completion { Complete, UnsupportedNumericalInput, UnknownCommand };
inline bool numerical(float value) {
    std::uint32_t word;std::memcpy(&word,&value,4);
    return (word&0x7fffffffu)<=0x461c4000u; // finite |value| <= 10,000
}

inline float clamp(float x, float low, float high) { return x < low ? low : x > high ? high : x; }
inline float magnitude2(float x, float y) { return std::sqrt(x*x + y*y); }
inline void normalize2(float& x, float& y) {
    const float square = x*x + y*y;
    if (square != 0.0f) { const float inverse = 1.0f / std::sqrt(square); x = x*inverse; y = y*inverse; }
}
inline void normalized_axes(float& x, float& y) {
    x=clamp(x,-1.0f,1.0f); y=clamp(y,-1.0f,1.0f);
    // The original Walk/Run use a three-component vector with a positive-zero Z.
    const float square=(x*x+y*y)+0.0f;
    if (1.0f < std::sqrt(square)) {
        const float inverse=1.0f/std::sqrt(square);x=x*inverse;y=y*inverse;
    }
}
inline void add_axis(WalkWords& state, unsigned axis, float amount) {
    for(unsigned i=0;i<3;++i) state.setf(0xe0+4*i,state.f(0xe0+4*i)+state.f(axis+4*i)*amount);
}
inline void walk(WalkWords& state,float forward,float side) {
    const auto flags=state.u(0xf8);if(!(flags&0x18ffu))return;
    normalized_axes(forward,side);
    add_axis(state,(flags&0x18fcu)?0x8c:0x74,state.f(0x11c)*forward);
    add_axis(state,0x80,state.f(0x11c)*side);
}
inline void run(WalkWords& state,float forward,float side) {
    const auto flags=state.u(0xf8);if(!(flags&0x18ffu))return;
    const float raw_forward=forward;
    normalized_axes(forward,side);
    const bool fast=state.f(0x5c)<raw_forward;
    float speed=state.f(0x11c);
    if(fast) {
        const bool restricted=(flags&0x18fcu)?(flags&0x1800u)!=0:(flags&0x2000u)!=0;
        speed=state.f(restricted?0x11c:0x120);
    }
    add_axis(state,(flags&0x18fcu)?0x8c:0x74,speed*forward);
    add_axis(state,0x80,state.f(fast?0x120:0x11c)*side);
}
inline void move(WalkWords& state,float forward,float side) {
    const float magnitude=magnitude2(forward,side);
    if(state.f(0x58)<magnitude) {
        normalize2(forward,side);
        if(state.f(0x5c)<magnitude)run(state,forward,side);else walk(state,forward,side);
    }
}
inline void swim_up(WalkWords& state,float amount) {
    if(!(state.u(0xf8)&0x18fcu))return;
    const float force=state.f(0x12c)*clamp(amount,-1.0f,1.0f);
    state.setf(0xe0,state.f(0xe0)+force*0.0f);
    state.setf(0xe4,state.f(0xe4)+force);
    state.setf(0xe8,state.f(0xe8)+force*0.0f);
}
inline void turn_left(WalkWords& state,float amount) {
    amount=clamp(amount,-1.0f,1.0f);const float rate=state.f(0x124);
    state.setf(0xec,state.f(0xec)+(rate+0.0f)*amount);
    state.setf(0xf0,state.f(0xf0)+(rate*0.0f+0.0f)*amount);
    state.setf(0xf4,state.f(0xf4)+(rate*0.0f+0.0f)*amount);
}
inline void pitch_down(WalkWords& state,float amount) {
    const bool liquid=(state.u(0x180)&0x10a8u)!=0;
    amount=clamp(amount,liquid?0.0f:-1.0f,1.0f);
    const float rate=state.f(liquid?0x12c:0x128);
    const unsigned at=liquid?0xe0:0xec;
    const float y=(rate*(liquid?-1.0f:1.0f)+0.0f)*amount;
    state.setf(at,state.f(at)+(rate*0.0f+0.0f)*amount);
    state.setf(at+4,state.f(at+4)+y);
    state.setf(at+8,state.f(at+8)+(rate*0.0f+0.0f)*amount);
}
inline void target_heading(WalkWords& state,float heading) {
    state.setf(0x108,heading);
    const float delta=heading-state.f(0xbc);
    if(3.1415927410125732421875f<delta)heading=heading-6.283185482025146484375f;
    else if(delta < -3.1415927410125732421875f)heading=heading+6.283185482025146484375f;
    if(state.f(0xbc)<heading)turn_left(state,1.0f);
    if(heading<state.f(0xbc))turn_left(state,-1.0f);
}
// Public dispatch accepts the bounded finite domain verified by the source
// oracle. Fields outside the declared numerical set are opaque and preserved.
inline Completion apply(WalkWords& state,Command command,float a,float b=0.0f) {
    if(static_cast<unsigned>(command)>6)return Completion::UnknownCommand;
    if(!numerical(a)||!numerical(b))return Completion::UnsupportedNumericalInput;
    constexpr unsigned numerical_fields[] = {0x58u,0x5cu,0x74u,0x78u,0x7cu,0x80u,0x84u,0x88u,0x8cu,0x90u,0x94u,0xbcu,
                          0xe0u,0xe4u,0xe8u,0xecu,0xf0u,0xf4u,0x11cu,0x120u,0x124u,0x128u,0x12cu};
    for(unsigned offset : numerical_fields) {
        const float value=state.f(offset);
        if(!numerical(value))return Completion::UnsupportedNumericalInput;
    }
    switch(command) {
        case Command::Walk:walk(state,a,b);break;
        case Command::Run:run(state,a,b);break;
        case Command::Move:move(state,a,b);break;
        case Command::SwimUp:swim_up(state,a);break;
        case Command::TurnLeft:turn_left(state,a);break;
        case Command::PitchDown:pitch_down(state,a);break;
        case Command::SetTargetHeading:target_heading(state,a);break;
    }
    return Completion::Complete;
}
}
#endif
