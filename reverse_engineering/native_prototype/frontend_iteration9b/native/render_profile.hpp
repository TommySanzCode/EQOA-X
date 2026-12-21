#pragma once
#include <cstdint>

namespace eqoa_frontend { namespace render_profile {
enum class Part : unsigned { Clear, Texture, TextMeasure, TextDraw, Fade, Rectangle, Button, BackgroundCopy, Count };
struct Counter { std::uint64_t microseconds=0; std::uint32_t calls=0; };
struct Report { Counter parts[unsigned(Part::Count)]{}; bool clock_enabled=false; };
struct State {
    std::uint64_t (*clock)(void*)=nullptr; void* context=nullptr;
    Report report{}; unsigned depth[unsigned(Part::Count)]{};
};
inline State& state(){static State value;return value;}
// This observer clock is independent of the original simulation clock.
inline void set_clock(std::uint64_t(*clock)(void*),void* context){state().clock=clock;state().context=context;}
inline void reset_frame(){auto&s=state();s.report=Report{};s.report.clock_enabled=s.clock!=nullptr;}
inline Report report(){return state().report;}
inline const char* name(Part p){switch(p){
    case Part::Clear:return "clear";case Part::Texture:return "texture";
    case Part::TextMeasure:return "text_measure";case Part::TextDraw:return "text_draw";
    case Part::Fade:return "fade";case Part::Rectangle:return "rectangle";
    case Part::Button:return "button";case Part::BackgroundCopy:return "background_copy";
    default:return "unknown";
}}
struct Scope {
    unsigned index; bool outer; std::uint64_t begin=0;
    explicit Scope(Part p):index(unsigned(p)),outer(state().depth[index]++==0){
        auto&s=state();++s.report.parts[index].calls;
        if(outer&&s.clock)begin=s.clock(s.context);
    }
    ~Scope(){auto&s=state();if(outer&&s.clock){const auto end=s.clock(s.context);if(end>=begin)s.report.parts[index].microseconds+=end-begin;}--s.depth[index];}
    Scope(const Scope&)=delete;Scope& operator=(const Scope&)=delete;
};
}}
