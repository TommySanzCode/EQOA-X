// Object-only materialization of the recovered inline contracts. This unit is
// for target compilation checks; it is not an application entry point or XBE.
#include "../native/startup_title.hpp"
#include "../native/original_timer.hpp"
namespace title=eqoa_frontend::startup_title;
namespace timer=eqoa_frontend::original_timer;
extern "C" bool eqoa_frt7_title_frame(title::State* s,const title::Services* c){return title::frame(*s,*c);}
extern "C" bool eqoa_frt7_title_complete(title::State* s,const title::Services* c,int result){return title::startup_complete_message(*s,*c,result);}
extern "C" void eqoa_frt7_title_close_child(title::State* s,std::uintptr_t child){title::child_close_message(*s,child);}
extern "C" bool eqoa_frt7_timer_init(timer::State* s,const timer::Port* p){return timer::initialize(*s,*p);}
extern "C" bool eqoa_frt7_timer_close(timer::State* s,const timer::Port* p){return timer::close(*s,*p);}
extern "C" bool eqoa_frt7_timer_irq(timer::State* s,const timer::Port* p){return timer::delivered_interrupt(*s,*p);}
extern "C" std::uint64_t eqoa_frt7_timer_get(const timer::State* s){return timer::get_time(*s);}
