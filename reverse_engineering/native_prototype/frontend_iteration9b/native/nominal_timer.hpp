#pragma once
#include <cstdint>

namespace eqoa_frontend { namespace nominal_timer {
enum class Boundary { None, Uninitialized, MissingPlatform, FrequencyQueryFailed,
    InvalidFrequency, CounterQueryFailed, NegativeCounter, CounterWentBackwards,
    ArithmeticOverflow };
struct Platform {
    bool (*frequency)(std::int64_t*,void*)=nullptr;
    bool (*counter)(std::int64_t*,void*)=nullptr;
    void* context=nullptr;
};
Platform native_platform();
struct Report {
    Boundary boundary=Boundary::Uninitialized;
    std::uint64_t frequency=0,epoch=0,last_counter=0,last_time=0;
    bool started=false;
};
// Exact ideal rational conversion, using checked two-word integer arithmetic.
// Returned units wrap as the original 64-bit SystemTime does. False reports an
// unsupported frequency/quotient range and leaves output unchanged.
bool convert(std::uint64_t elapsed,std::uint64_t frequency,std::uint64_t& output);
class Timer {
public:
    explicit Timer(Platform platform=native_platform()):platform_(platform){}
    Timer(const Timer&)=delete;
    Timer& operator=(const Timer&)=delete;
    // Call once at the task-owned launcher epoch. This does not change movie,
    // audio, UI cadence or global system clocks.
    bool start();
    bool read(std::uint64_t& output);
    Report report()const{return report_;}
    bool valid()const{return report_.started&&report_.boundary==Boundary::None;}
    // Use together with an explicit time_valid callback. The controller must
    // check validity before committing or writing a session key.
    std::uint64_t callback_time(){std::uint64_t t=0;read(t);return t;}
private:
    Platform platform_;
    Report report_{};
};
}}
