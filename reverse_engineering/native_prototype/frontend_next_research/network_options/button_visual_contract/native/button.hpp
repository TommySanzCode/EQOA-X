#pragma once
#include <cstdint>
namespace eqoa::ntgui_button_visual {
enum class Status:std::uint32_t {Ok,InvalidOwnedInput,UnsupportedDescriptor,InvalidService,ServiceFailure,Reentrant};
struct Transition {std::int64_t current=0,goal=1000,divisor=8,fraction=0;};
struct State {std::int32_t selected=0;std::uint32_t active=0;Transition transition{};Status status=Status::Ok;bool busy=false;};
struct Color {std::uint8_t bytes[16]{};};
struct Bank {Color primary{},secondary{},text{};std::int32_t style=0;};
// Exact source banks950/960/970/980 and990/9a0/9b0/9c0 respectively.
struct Config {Bank nonzero{},zero{};};
enum class Target:std::uint32_t {Pane,Label};
struct Property {std::uint32_t id=0;const Color* color=nullptr;std::int64_t scalar=0;};
struct Scratch {Color primary{},secondary{},text{};Property pane[3]{},label[1]{};};
struct Services {
 void* user=nullptr;
 bool (*apply)(void*,Target,const Property*,std::uint32_t)=nullptr;
 bool (*draw)(void*,Target)=nullptr;
};
// Helpers retain prior source effects on a callback failure, latch native status,
// and reject synchronous reentry. State/scratch/config/services must be disjoint
// borrowed live storage. Callbacks may update source state, but not busy/status,
// scratch or configuration, and must not retain the borrowed property pointers.
// The original primitive draw/event/reset callbacks are literal jr-ra/nop.
Status initialize(State&) noexcept; // Derived active/transition fields only.
Status event(State&,std::uint16_t type,std::int64_t& result) noexcept;
Status reset(State&) noexcept;
Status draw(State&,const Config&,Scratch&,const Services&) noexcept;
// Bounded91c-only property delta AFTER the real inherited15662c update. No
// geometry, color-bank, style, text or other property dispatch is implemented.
struct StateDelta {std::int32_t before=0,after=0;std::int64_t inherited_result=0;};
Status state_property_after_base(State&,const StateDelta&,void* user,
 bool (*invalidate)(void*),std::int64_t& result) noexcept;
}
