#include "title_animation.hpp"
#include "title_rng.hpp"
#include <cmath>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <locale>
#include <vector>
using namespace eqoa_frontend;
namespace {
struct Trace {
    OriginalRandState rng{1};
    std::vector<std::int32_t> random_values;
    std::vector<float> sine_arguments,sine_results;
    std::vector<AnimationDrawCommand> commands;
    static std::int32_t random(void* p) {
        Trace& t=*static_cast<Trace*>(p);const auto r=original_rand(t.rng);t.random_values.push_back(r);return r;
    }
    static float sine(float f,void* p) {
        Trace& t=*static_cast<Trace*>(p);float r=std::sin(f);t.sine_arguments.push_back(f);t.sine_results.push_back(r);return r;
    }
    static void emit(const AnimationDrawCommand& d,void* p) { static_cast<Trace*>(p)->commands.push_back(d); }
    void clear() { random_values.clear();sine_arguments.clear();sine_results.clear();commands.clear(); }
};
void state_json(const AnimationState& s) {
    std::cout<<"{\"sequence_phase\":"<<s.sequence_phase<<",\"parity\":"<<s.parity
             <<",\"island_phase\":"<<s.island_phase<<",\"crossfade_phase\":"<<s.crossfade_phase
             <<",\"ship_count\":"<<s.ship_count<<",\"ship_direction\":"<<s.ship_direction
             <<",\"atlas4_count\":"<<s.atlas4_count<<",\"atlas4_position\":"<<s.atlas4_position<<",\"burst\":[";
    for(int i=0;i<8;++i) {if(i)std::cout<<',';const auto& b=s.burst[i];std::cout<<"{\"count\":"<<b.count<<",\"x\":"<<b.x<<",\"y\":"<<b.y<<'}';}
    std::cout<<"]}";
}
template<typename T> void array_json(const std::vector<T>& v) {
    std::cout<<'[';for(std::size_t i=0;i<v.size();++i){if(i)std::cout<<',';std::cout<<v[i];}std::cout<<']';
}
}
int main() {
    std::cout.imbue(std::locale::classic());std::cout<<std::setprecision(9)<<std::boolalpha;
    Trace trace;AnimationCallbacks cb={Trace::random,Trace::sine,Trace::emit,&trace,&trace,&trace};
    auto s=animation_cold_start();
    std::cout<<"{\"schema\":\"EQOA_FRONTIERS_ANIMATION_TRACE1\",\"scope\":\"Portable command trace; no PS2 or Xbox execution.\","
                "\"rng\":{\"algorithm\":\"Recovered BOOT rand: state=state*0x41c64e6d+0x3039; result=state&0x7fffffff\","
                "\"seed\":1,\"seed_is_authored_trace_input\":true,\"external_interleaved_calls\":0},"
                "\"sine\":\"Host C++ std::sin(float), explicitly supplied callback; original math equivalence unmeasured.\","
                "\"call_index_origin\":0,\"draw_enabled\":true,\"loaded_atlas_mask\":15,\"cold_state\":";
    state_json(s);const auto reset=animation_reset(s,cb);if(!reset.valid)return 3;
    std::cout<<",\"reset\":{\"shared_bird_delay\":"<<reset.shared_bird_delay<<",\"random_values\":";
    array_json(trace.random_values);std::cout<<",\"rng_state_after\":"<<trace.rng.value<<"},\"reset_state\":";
    state_json(s);std::cout<<",\"frames\":[";
    bool first=true;std::uint32_t total_random=0,total_commands=0;
    for(int call=0;call<=300;++call) {
        trace.clear();const auto before=s;const auto rng_before=trace.rng.value;
        const auto result=animation_step(s,true,15,cb);
        if(!result.valid || !result.processed)return 2;
        total_random+=result.random_calls;total_commands+=result.command_count;
        if(call!=0 && call!=1 && call!=60 && call!=120 && call!=300)continue;
        if(!first)std::cout<<',';
        first=false;
        std::cout<<"{\"call\":"<<call<<",\"state_before\":";state_json(before);std::cout<<",\"state_after\":";state_json(s);
        std::cout<<",\"rng_state_before\":"<<rng_before<<",\"rng_state_after\":"<<trace.rng.value
                 <<",\"random_values\":";array_json(trace.random_values);
        std::cout<<",\"sine_arguments\":";array_json(trace.sine_arguments);std::cout<<",\"sine_results\":";array_json(trace.sine_results);
        std::cout<<",\"commands\":[";
        for(std::size_t i=0;i<trace.commands.size();++i) {
            if(i)std::cout<<',';
            const auto& d=trace.commands[i];
            std::cout<<"{\"resourceHash\":"<<d.resourceHash<<",\"flags\":"<<d.flags<<",\"blend\":"<<d.blend
                     <<",\"alpha\":"<<d.alpha<<",\"dstX\":"<<d.dstX<<",\"dstY\":"<<d.dstY
                     <<",\"srcX\":"<<d.srcX<<",\"srcY\":"<<d.srcY<<",\"width\":"<<d.width<<",\"height\":"<<d.height
                     <<",\"materialQuad\":"<<d.materialQuad<<'}';
        }
        std::cout<<"]}";
    }
    std::cout<<"],\"calls_executed\":301,\"step_random_calls\":"<<total_random<<",\"total_random_calls\":"<<(total_random+reset.random_calls)<<",\"total_commands\":"<<total_commands<<"}\n";
}
