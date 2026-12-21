#include "runtime.hpp"
#include "runtime_issues.hpp"
#include "render_profile.hpp"
#include "renderer.hpp"
#include "options.hpp"
#include "options_blob.hpp"
#include "memory_error.hpp"
#include "memory_words.hpp"
#include "fade.hpp"
#include "startup.hpp"
#include "eula.hpp"
#include "startup_assets.hpp"
#include "controller_startup.hpp"
#include "play_gate.hpp"
#include "play_memory.hpp"
#include "play_words.hpp"
#include "options_words.hpp"
#include "ui_geometry.hpp"
#include "startup_adapter.hpp"
#include "startup_title.hpp"
#include "startup_memory_view.hpp"
#include "startup_progress.hpp"
#include "../../frontend_next_research/network_options/native_index/index_reader.hpp"
#include "../../frontend_next_research/network_options/play_notice/notice.hpp"
#include "../../frontend_next_research/battle_music/controller.hpp"
#include "../../frontend_next_research/battle_music/driver.hpp"
#include "../../front_end_fidelity/native/title_layout.hpp"
#include "../../front_end_fidelity/native/title_animation.hpp"
#include "../../front_end_fidelity/native/title_rng.hpp"
#include <algorithm>
#include <cmath>
#include <cstring>
#include <cstdio>
#include <new>
#include <type_traits>
namespace eqoa_frontend {
namespace {
namespace notice = eqoa::play_notice;
enum class Focus { Title, Options, Confirmation, Memory, PlayMemory, Legal, Eula, Controller, None, StartupMemory, PlayNotice };
struct WindowState {
    int x=0,y=0,width=300,lines=7,title=0,margin=18;
    char title_text[32]{};bool direct_title=false;
    float opacity=0;bool open=false;std::int64_t pulse=0;
};
struct State {
    TitleInputState title;PadEdgeCache pad;AnimationState animation;OriginalRandState rng;
    options::State opts;options::GameOptions values{};
    options::StorageIO storage{};options::StorageSession session{};options::Blob blob{};
    RuntimeStorageReport storage_report{false,false,-1,-1,-1};
    ui_audio::Mixer audio;
    battle_stream::Player battle_player;
    battle_music::Stream battle_stream;
    battle_music::Battle battle;
    battle_music::Boundary battle_boundary=battle_music::Boundary::None;
    WindowState windows[11];Focus focus=Focus::Title;
    startup_title::State startup_title;
    startup_memory::State startup_memory;
    startup_memory::View startup_last_view;
    startup_memory::ViewBoundary startup_view_boundary=startup_memory::ViewBoundary::None;
    bool startup_child_registered=false;
    RuntimePhase phase=RuntimePhase::Title;
    startup::LegalState legal;
    startup::EulaState eula;
    startup::ControllerNoticeState controller;
    std::int64_t(*clock)(void*)=nullptr;void* clock_context=nullptr;
    memory::SaveError memory;
    play::State play_gate;
    play::MemoryState play_memory;
    notice::State play_notice;
    notice::Boundary notice_adapter_boundary=notice::Boundary::None;
    std::uint32_t network_queries=0;
    RuntimePlayReport play_report{0,0,RuntimePlayBoundary::Idle,false,false,-1,-1,0,-1};
    Fade fade;
    std::int64_t now=0,title_pulse=0;std::uint32_t frames=0,unsupported=0;
    RuntimeIssues issues{};
    Renderer* render=nullptr;
} state;
void record_issue(const char* action,std::uint32_t line,int detail=0){
    ++state.unsupported;state.issues.count=state.unsupported;
    state.issues.last={action,line,state.frames,int(state.phase),state.title.selection,detail};
    if(state.issues.count==1)state.issues.first=state.issues.last;
}
// These value owners have no external resources. Reconstruct them only after
// the detach barriers below have released every borrowed worker reference.
// Assignment from T{} would put the 256KiB Player ring on the Xbox's64KiB stack.
template<class T> void reset_value_in_place(T& value){
    static_assert(std::is_trivially_destructible<T>::value,"Reset requires a resource-free value owner");
    value.~T();new(&value) T{};
}
// Stable, allocation-free adapter storage. The externally owned backend and
// clock context remain live until runtime_detach_preparation() joins all I/O.
alignas(startup_adapter::Adapter) unsigned char startup_adapter_bytes[sizeof(startup_adapter::Adapter)];
startup_adapter::Adapter* preparation_adapter=nullptr;
preparation::Backend* preparation_backend=nullptr;
startup_adapter::RuntimeServices preparation_runtime{};
battle_stream::Driver* battle_driver=nullptr;
network_index::Reader* network_reader=nullptr;
std::uint32_t background[640*448];
options::Callbacks callbacks();
memory::Callbacks memory_callbacks();
startup::LegalCallbacks legal_callbacks();
startup::EulaCallbacks eula_callbacks();
startup::ControllerNoticeCallbacks controller_callbacks();
play::MemoryCallbacks play_memory_callbacks();
int load_options_from_storage(bool apply_audio);
void attempt_play();
startup_title::Services startup_title_callbacks();
void draw_startup_progress(WindowState&,int,int,int,float);
ui_audio::StreamServices battle_transport();
battle_music::Services battle_control();
// SUPPORT Init resets margin18; SetTitle(nonnull), including an empty title,
// reserves margin24. Init preserves the preceding title and opacity/target.
int window_height(const WindowState& w){return w.lines*17+2*w.margin;}
int row_y(const WindowState& w,int row){return w.y-(window_height(w)>>1)+w.margin+5+17*row;}
WindowState& window(options::Window w){return state.windows[static_cast<unsigned>(w)];}
float eased(const WindowState& w){return 1-(1-w.opacity)*(1-w.opacity);}
float pulse(const WindowState& w){return title_tick_pulse(state.now-w.pulse,w.opacity);}
void geometry_emit(const ui_geometry::Command&,void*); // implemented below
void draw_window(WindowState& w);
void draw_frame(WindowState& w,int x,int row,int width,int lines,unsigned flags);
void draw_scroll(WindowState& w,int x,int row,int width,float value,unsigned flags);
// All displayed English is emitted from the original dictionary by the source
// recovery helper. Authored controls are limited to replacing PS2 button glyphs.
const char* word(int id){if(id==0x716)return startup::controller_notice_word();const char* s=options::original_word(id);if(*s)return s;s=memory::original_word(id);if(*s)return s;s=startup_memory::original_startup_word(id);if(*s)return s;s=play::original_word(id);return *s?s:startup_assets::word(id);}
void geometry_emit(const ui_geometry::Command& c,void*){
    const auto* s=assets::ui_sprite(c.id);
    state.render->blit(s->texture_hash,float(c.x),float(c.y),s->src_x,s->src_y,
       c.source_width,c.source_height,c.alpha,c.flags,c.target_width,c.target_height,c.blend);
}
ui_geometry::Output geometry(){return {geometry_emit,nullptr};}
void draw_window(WindowState& w){
    volatile float next=w.opacity+(w.open?0.15f:-0.2f);w.opacity=std::max(0.0f,std::min(1.0f,float(next)));
    const int x=w.x-(w.width>>1),y=w.y-(window_height(w)>>1),h=window_height(w);
    const ui_geometry::FramePiece inner[8]={{0x2c,0},{0x2d,0},{0x2e,0},{0x34,0},{0x32,0},{0x31,0},{0x30,0},{0x2f,0}};
    const ui_geometry::FramePiece outer[8]={{0x24,0},{0x25,0},{0x24,1},{0x2a,1},{0x24,1},{0x25,0},{0x24,0},{0x2a,0}};
    ui_geometry::fill_frame(geometry(),x+10,y+10,w.width-19,h-20,inner,0x23,eased(w),3,true);
    ui_geometry::frame(geometry(),x,y,w.width,h,outer,eased(w),3,true);
    const auto* s=w.direct_title?w.title_text:w.title?word(w.title):"";
    if(s&&*s){const int width=state.render->text_width(s)+50;ui_geometry::TextAnchor a{};
      ui_geometry::bar(geometry(),w.x-(width>>1),y-11,width,0x21,0x22,eased(w),3,0,&a);
      state.render->text(s,a.x-(state.render->text_width(s)>>1),a.y-10,0xffffff,eased(w),false);}
}
void draw_frame(WindowState& w,int x,int row,int width,int lines,unsigned flags){
    const int px=w.x-(w.width>>1)+x-4,py=row_y(w,row)-7,ww=width+8,hh=lines*17+((flags&0x40)?0:4);
    const ui_geometry::FramePiece p[8]={{0x65,0},{0x66,0},{0x67,0},{0x68,0},{0x6a,0},{0x66,0},{0x69,0},{0x68,0}};
    ui_geometry::stretch(geometry(),0x3d,px,py,ww,hh,w.opacity*0.1f,3);
    ui_geometry::frame(geometry(),px,py,ww,hh,p,w.opacity,0,true);
    if(flags&0x20){const auto*s=assets::ui_sprite(0x80);state.render->ui(0x80,px-s->width-3,py+(hh>>1)-(s->height>>1),pulse(w));state.render->ui(0x80,px+ww+3,py+(hh>>1)-(s->height>>1),pulse(w),1);}
}
void draw_scroll(WindowState& w,int x,int row,int width,float value,unsigned flags){
    const int px=w.x-(w.width>>1)+x,py=row_y(w,row);
    ui_geometry::bar(geometry(),px,py-4,width,0xa5,0xa4,w.opacity,3,0,nullptr);
    if(flags&0x20){const auto*s=assets::ui_sprite(0x80);state.render->ui(0x80,px-s->width-3,py-7,pulse(w));state.render->ui(0x80,px+width+3,py-7,pulse(w),1);}
    const auto*s=assets::ui_sprite(0xa6);state.render->ui(0xa6,px+int(value*(width-s->width)),py-4,w.opacity);
}
void draw_startup_progress(WindowState& w,int x,int row,int width,float value){
    const startup_progress::Window window{w.x,w.y,w.width,window_height(w),w.margin,21,w.opacity};
    const startup_progress::Output output{[](const startup_progress::Command& c,void*){
        if(c.kind==startup_progress::Kind::Sprite){geometry_emit(c.sprite,nullptr);return;}
        const auto& s=c.solid;const auto& first=s.vertices[0];const auto& last=s.vertices[2];
        state.render->solid_rectangle(first.x,first.y,last.x,last.y,{s.red,s.green,s.blue,s.alpha},s.blend,s.material_dither);
    },nullptr};
    if(startup_progress::draw(window,x,row,width,value,output)!=startup_progress::Result::Emitted)record_issue(__func__,__LINE__);
}
void rich_text(const char* s,int x,int center_y,unsigned rgb,float opacity,float tick,float button_opacity,bool shadow){
    Renderer& r=*state.render;char segment[512];unsigned n=0;
    auto flush=[&](){segment[n]=0;r.text(segment,x,center_y-10,rgb,opacity,shadow);x+=r.text_width(segment);n=0;};
    for(std::size_t i=0;s[i];++i){
        if(s[i]!='|'){if(n<sizeof(segment)-1)segment[n++]=s[i]=='\r'?' ':s[i];continue;}
        flush();if(!s[i+1])break;const char c=s[++i];
        if(c=='q'||c=='w'){r.ui(c=='q'?0x59:0x58,x,center_y-6,tick);x+=16;}
        else if(c=='x'||c=='t'){r.xbox_button(c=='x'?'A':'B',x,center_y-5,button_opacity);x+=18;}
        else if(c=='|'){segment[n++]='|';}
        else {record_issue(__func__,__LINE__);}
    }flush();
}
int rich_width(const char* s,std::size_t length){int width=0;for(std::size_t i=0;i<length&&s[i];++i){
    if(s[i]=='|'){if(i+1>=length||!s[i+1])break;const char c=s[++i];if(c=='q'||c=='w')width+=16;else if(c=='x'||c=='t')width+=18;else if(c=='|'){const auto*g=assets::glyph('|');width+=g?g->advance:0;}}
    else{const auto*g=assets::glyph(static_cast<unsigned char>(s[i]=='\r'?' ':s[i]));if(g)width+=g->advance;}}
    return width;
}
int text_box(WindowState& w,const char* s,int x,int row,int width,int max_lines,unsigned flags,unsigned rgb,bool measure=false){
    // Source checks each prefix BEFORE adding its current character. Preserve
    // that order, including its final-character overflow behavior.
    const int left=w.x-(w.width>>1)+x;std::size_t start=0,i=0,last_space=0,last_change=0;int previous_width=0,line=0;
    auto emit_line=[&](std::size_t end){char b[1024];const auto n=std::min(end-start,sizeof(b)-1);std::memcpy(b,s+start,n);b[n]=0;
        int dx=left;int actual=rich_width(b,n);if(flags&8)dx+=(width>>1)-(actual>>1);else if(flags&16)dx+=width-actual;
        if(!measure)rich_text(b,dx,row_y(w,row+line),rgb,1,pulse(w),w.opacity,(flags&1)!=0);
        ++line;};
    while(s[i]&&line<max_lines){
        if(s[i]=='\n'){emit_line(i);start=++i;last_space=last_change=0;previous_width=0;continue;}
        const int current=rich_width(s+start,i-start);
        if(current<width-8){if(current!=previous_width)last_change=i;previous_width=current;if(s[i]==' ')last_space=i;++i;}
        else{std::size_t next=last_space?last_space+1:last_change;
            if(next<=start){next=i>start?i:i+1;}
            emit_line(next);start=i=next;last_space=last_change=0;previous_width=0;}
    }
    if(i>start&&line<max_lines)emit_line(i);
    return line;
}
std::int64_t startup_now(void*){return state.clock?state.clock(state.clock_context):state.now;}
void startup_release(void*){state.focus=Focus::None;}
void legal_draw(const startup::LegalDraw& d,void*){
    state.render->blit(d.resource,float(d.x),float(d.y),0,0,512,512,d.opacity,d.flags,0,0,d.blend);
}
startup::LegalCallbacks legal_callbacks(){return {startup_now,legal_draw,startup_release,nullptr};}
void eula_window(const startup::EulaWindow& d,void*){
    auto&w=state.windows[5];w.open=false;w.opacity=0;
    w.x=d.center_x;w.y=d.center_y;w.width=d.width;w.lines=d.rows;w.title=d.title_word;w.margin=24;w.open=true;
    // Source Close/Init/Open does not reset the window's tick pulse.
}
void eula_pulse(void*){state.windows[5].pulse=state.now;}
void startup_sound(int id,void*){if(state.audio.play(id)<0)record_issue(__func__,__LINE__);}
void eula_notice(const startup::EulaNotice& d,void*){
    auto&w=state.windows[6];char text[1024];std::snprintf(text,sizeof(text),"%s\n\n%s",word(d.first_word),word(d.second_word));
    w.x=d.center_x;w.y=d.center_y;w.width=d.width;w.lines=20;
    w.lines=text_box(w,text,0,0,d.width-80,256,0,0,true)+3;
    w.opacity=0;w.open=true;w.title=d.title_word;w.margin=24;
}
void eula_draw(const startup::EulaDraw& d,void*){
    auto&w=state.windows[5];ui_geometry::rect(geometry(),0x20,-1,-1,642,450,1,3);
    draw_window(w);draw_frame(w,d.frame_x,d.frame_row,d.frame_width,d.frame_rows,0);
    // SUPPORT0x8c61d0/0x8c6578/0x8c22f0: frame then top/middle/bottom
    // scrollbar pieces, then the original slider at trunc(fraction*travel).
    if(d.scroll_fraction>=0&&d.scroll_fraction<=1){
        const int px=w.x-(w.width>>1)+d.frame_x+d.frame_width;
        const int py=row_y(w,d.frame_row)-7,h=d.frame_rows*17+4;
        const auto*top=assets::ui_sprite(0x51);const auto*bottom=assets::ui_sprite(0x53);const auto*slider=assets::ui_sprite(0x54);
        ui_geometry::sprite(geometry(),0x51,px,py,w.opacity,3);
        ui_geometry::vertical(geometry(),0x52,px,py+top->height,h-top->height-bottom->height,w.opacity,3);
        ui_geometry::sprite(geometry(),0x53,px,py+h-bottom->height,w.opacity,3);
        volatile float travel=d.scroll_fraction*float(h-slider->height);
        ui_geometry::sprite(geometry(),0x54,px-1,py+int(travel),w.opacity,3);
    }
    for(int row=0;row<d.visible_rows;++row){
        const auto* span=startup_assets::eula_line(d.first_line+row);char text[256];
        if(!span){record_issue(__func__,__LINE__);continue;}
        const auto*begin=startup_assets::eula_text()+span->offset;unsigned n=0;
        // Original VIUIWindow::Text routes through one-line TextBox, which
        // terminates before LF. Preserve every preceding character/space.
        for(unsigned i=0;i<span->length&&begin[i]!='\n'&&n<sizeof(text)-1;++i)text[n++]=char(begin[i]);
        text[n]=0;rich_text(text,w.x-(w.width>>1)+d.text_x,row_y(w,d.first_row+row),0,1,pulse(w),w.opacity,false);
    }
    for(const auto& b:d.buttons){char text[128];std::snprintf(text,sizeof(text),b.selected?"|q%s|w":"%s",word(b.word));
        rich_text(text,w.x-(w.width>>1)+b.x,row_y(w,b.row),b.selected?0x0a3246u:0,1,pulse(w),w.opacity,false);}
    if(d.notice_active){
        auto&n=state.windows[6];char text[1024];std::snprintf(text,sizeof(text),"%s\n\n%s",word(0x63a),word(0x63b));
        draw_window(n);text_box(n,text,40,1,420,n.lines-2,8,0);
        std::snprintf(text,sizeof(text),"|q%s|w",word(0x312));text_box(n,text,0,n.lines-1,500,1,8,0);
    }
}
startup::EulaCallbacks eula_callbacks(){return {eula_window,eula_pulse,startup_sound,eula_notice,startup_release,eula_draw,nullptr};}
void controller_effect(const startup::ControllerNoticeEffect& e,void*){
    using K=startup::ControllerNoticeKind;auto&w=state.windows[7];
    switch(e.kind){
    case K::CloseImmediate:w.open=false;w.opacity=0;break;
    case K::InitWindow:w.x=e.x;w.y=e.y;w.width=e.width;w.lines=e.rows;w.margin=18;break;
    case K::SetTitle:w.title=e.word_or_id;w.direct_title=false;w.margin=24;break;
    case K::OpenImmediate:w.open=true;w.opacity=1;break;
    case K::Background:ui_geometry::rect(geometry(),e.word_or_id,e.x,e.y,e.width,e.rows,1,e.flags);break;
    case K::DrawWindow:draw_window(w);break;
    case K::Body:text_box(w,word(e.word_or_id),e.x,e.y,e.width,e.rows,e.flags,0);break;
    case K::Footer:{char text[64];std::snprintf(text,sizeof(text),"|x %s",word(e.word_or_id));text_box(w,text,e.x,e.y,e.width,e.rows,e.flags,0);break;}
    case K::Sound:startup_sound(e.word_or_id,nullptr);break;
    case K::ReleaseFocus:startup_release(nullptr);break;
    case K::Begin2D:case K::End2D:break;
    }
}
int controller_lines(std::uint32_t id,int width,void*){return text_box(state.windows[7],word(id),0,0,width,256,0,0,true);}
startup::ControllerNoticeCallbacks controller_callbacks(){return {controller_effect,controller_lines,nullptr};}
void memory_draw(const memory::View& v,void*){
    auto& w=state.windows[4];char text[2048];
    if(v.second_word)std::snprintf(text,sizeof(text),"%s %s",word(v.first_word),word(v.second_word));
    else std::snprintf(text,sizeof(text),"%s",word(v.first_word));
    // CountLines is the original TextBox measurement overload with256lines.
    const int lines=text_box(w,text,0,0,v.width-40,256,0,0,true);
    w.x=state.opts.center_x;w.y=state.opts.center_y;w.width=v.width;
    w.lines=lines+v.extra_lines;w.title=0;w.open=true;w.opacity=1;
    draw_window(w);text_box(w,text,20,0,v.width-40,lines,8,0);
    if(v.yes_no){
        for(int selection=0;selection<2;++selection){
            const bool selected=v.selection==selection;char button[128];
            std::snprintf(button,sizeof(button),selected?"|q%s|w":"%s",word(selection?22:21));
            text_box(w,button,(v.width/3)*(selection+1)-200,lines+1,400,1,8,selected?0x0a3246u:0);
        }
    }
}
void memory_complete(int result,void*){options::memory_complete(state.opts,result,callbacks());}
int startup_count_lines(const char* text,int width,int max_lines,void*){
    return text_box(state.windows[9],text,0,0,width,max_lines,0,0,true);
}
startup_title::Services startup_title_callbacks(){
    startup_title::Services c;
    c.remove_child=[](std::uintptr_t child,void*){
        if(child!=reinterpret_cast<std::uintptr_t>(&state.startup_memory)||!state.startup_child_registered){record_issue(__func__,__LINE__);return;}
        state.startup_child_registered=false;state.windows[9].open=false;state.windows[9].opacity=0;
    };
    c.open_memory=[](int node,int x,int y,void*){
        if(node!=30||state.startup_child_registered){record_issue(__func__,__LINE__);return;}
        startup_memory::start(state.startup_memory);state.startup_last_view=startup_memory::describe(node,0);state.startup_child_registered=true;
        // Original focus message0x127 closes immediately and opens gradually.
        // Per-node Init calls preserve this opacity across subsequent draws.
        auto& w=state.windows[9];w=WindowState{};w.x=x;w.y=y;w.open=true;w.opacity=0;
        state.focus=Focus::StartupMemory;
    };
    if(preparation_backend)c.storage_status=[](void*){
        const auto r=preparation_backend->status(false);
        return startup_title::Status{r.code,preparation_backend->report().boundary==preparation::Boundary::None};
    };
    // No native external-copy enforcement is claimed. Original readiness is
    // already committed before this optional service and ignores its result.
    c.apply_volume_class=[](unsigned cls,void*){state.audio.set_class_volume(cls,cls?state.values.music_volume:state.values.fx_volume);};
    c.focus_title=[](void*){state.focus=Focus::Title;};
    return c;
}
void startup_memory_complete(int result,void*){
    startup_title::child_close_message(state.startup_title,reinterpret_cast<std::uintptr_t>(&state.startup_memory));
    if(!startup_title::startup_complete_message(state.startup_title,startup_title_callbacks(),result))record_issue(__func__,__LINE__);
}
void draw_startup_memory(){
    if(!state.startup_child_registered||!state.startup_memory.active)return;
    auto& w=state.windows[9];startup_memory::DrawPlan plan;
    const bool run_services=state.startup_memory.boundary==startup_memory::Boundary::None;
    const auto before=run_services?startup_memory::describe(state.startup_memory.node,state.startup_memory.selection):state.startup_last_view;
    const startup_memory::ViewServices view_services{nullptr,startup_count_lines,nullptr};
    if(!startup_memory::make_draw_plan(before,view_services,plan,w.x,w.y)){
        state.startup_view_boundary=plan.boundary;record_issue(__func__,__LINE__);return;
    }
    int measured=plan.measured_lines;
    w.width=plan.width;w.lines=plan.rows;w.title=0;
    // MCERR prepares its measured window before invoking its services. Node63
    // writes the session before Draw; the other handlers draw the window first.
    if(before.node!=63)draw_window(w);
    auto after=before;
    const auto services=preparation_adapter?preparation_adapter->callbacks():startup_memory::Services{};
    const bool ok=!run_services||startup_memory::frame(state.startup_memory,services,&after);
    if(!ok)record_issue(__func__,__LINE__);
    state.startup_last_view=after;
    if(before.node==63)draw_window(w);
    const startup_memory::ViewServices cached{nullptr,[](const char*,int,int,void*p){return *static_cast<const int*>(p);},&measured};
    // Reuse the measured line count. Only the entered handler's post-operation
    // selection/progress changes; no extra font measurement or I/O is performed.
    if(!startup_memory::make_draw_plan(after,cached,plan,w.x,w.y)){
        state.startup_view_boundary=plan.boundary;record_issue(__func__,__LINE__);return;
    }
    auto draw_text=[&](const startup_memory::TextPlacement& p){text_box(w,p.text,p.x,p.row,p.width,p.max_lines,p.flags,p.color_index?0x0a3246u:0);};
    draw_text(plan.body);for(unsigned i=0;i<plan.button_count;++i)draw_text(plan.buttons[i]);
    if(plan.progress_bar)draw_startup_progress(w,plan.progress_x,plan.progress_row,plan.progress_width,plan.progress);
    if(preparation_adapter){
        const auto a=preparation_adapter->report();state.storage_report.last_save_result=a.options_save;
        state.storage_report.session_result=a.session_write_result;
        state.storage_report.domain_guard=a.boundary!=startup_adapter::Boundary::None;
    }
}
void play_memory_draw(const play::MemoryView&v,void*){
    auto&w=state.windows[8];char text[2048];
    if(v.format_word)std::snprintf(text,sizeof(text),"%s%s",word(v.format_word),word(v.body_word)+2); // Original leading %S.
    else std::snprintf(text,sizeof(text),"%s",word(v.body_word));
    const int lines=text_box(w,text,0,0,v.width-40,256,0,0,true);
    w.x=320;w.y=236;w.width=v.width;w.lines=lines+v.extra_lines;w.title=0;w.open=true;w.opacity=1;
    draw_window(w);text_box(w,text,20,0,v.width-40,lines,8,0);
    if(v.first_button){
        for(int i=0;i<(v.second_button?2:1);++i){
            const bool selected=!v.second_button||v.selection==i;
            std::snprintf(text,sizeof(text),selected?"|q%s|w":"%s",word(i?v.second_button:v.first_button));
            const int x=v.second_button?(v.width/3)*(i+1)-200:(v.width>>1)-200;
            text_box(w,text,x,lines+1,400,1,8,selected?0x0a3246u:0);
        }
    }
}
void play_memory_complete(int result,void*){
    // Original parent message0x1106 focuses title before inspecting the result.
    state.focus=Focus::Title;state.play_report.memory_completion=result;
    if(result==1){state.play_gate.memory_stage=2;return;}
    state.play_gate.memory_stage=0;
    options::blob_defaults(state.blob,0x300);state.values=options::source_defaults(0x300);
    load_options_from_storage(false);
    // Original now re-enters its initial readiness/McErr30 preparation. Stop at
    // that unported service boundary; a timer must not manufacture readiness.
    state.title.ready=false;
    if(preparation_adapter){state.startup_title=startup_title::State{};state.startup_title.counter=30;state.play_report.boundary=RuntimePlayBoundary::Idle;}
    else {state.play_report.boundary=RuntimePlayBoundary::StartupPreparationUnavailable;record_issue(__func__,__LINE__);}
}
void option_draw(const options::DrawCommand& c,void*){
    using K=options::DrawKind;using R=options::RichText;auto&w=window(c.window);
    if(c.kind==K::Window){draw_window(w);if(c.window==options::Window::Main){state.opts.center_x=w.x;state.opts.center_y=w.y;}return;}
    if(c.kind==K::Frame){draw_frame(w,c.x,c.row,c.width,c.lines,c.flags);return;}
    if(c.kind==K::HorizontalScroll){draw_scroll(w,c.x,c.row,c.width,c.value,c.flags);return;}
    if(c.kind==K::TickRight){state.render->ui(0x59,w.x-(w.width>>1)+c.x-16,row_y(w,c.row)-5,c.selected?pulse(w):1);return;}
    char rich[1024];const char* text=word(c.word_id);
    if(c.rich==R::SelectedArrows){std::snprintf(rich,sizeof(rich),"|q%s|w",text);text=rich;}
    else if(c.rich==R::SelectCancelFooter){std::snprintf(rich,sizeof(rich),"|x %s   |t %s",text,word(c.second_word_id));text=rich;}
    else if(c.rich==R::BackFooter){std::snprintf(rich,sizeof(rich),"|t %s",text);text=rich;}
    else if(c.rich==R::ErrorParagraphs){std::snprintf(rich,sizeof(rich),"%s\n\n%s",text,word(c.second_word_id));text=rich;}
    const unsigned color=c.selected?0x0a3246u:0;
    text_box(w,text,c.x,c.row,c.kind==K::Text?640:c.width,c.kind==K::Text?1:c.lines,c.flags,color);
}
void option_effect(const options::Effect&e,void*){
    using E=options::EffectKind;auto&w=window(e.window);
    switch(e.kind){
    case E::ResetPulse:w.pulse=state.now;break;
    case E::InitWindow:w.x=e.a;w.y=e.b;w.width=e.c;w.lines=e.d;w.margin=18;break;
    case E::OpenWindow:w.open=true;if(e.a)w.opacity=1;break;
    case E::CloseWindow:w.open=false;if(e.a)w.opacity=0;break;
    case E::SetTitle:w.title=e.a;w.direct_title=false;w.margin=24;break;
    case E::FocusConfirmation:options::focus_leave(options::Origin::Confirmation,callbacks());state.focus=Focus::Confirmation;options::confirmation_focus(state.opts,callbacks());break;
    case E::FocusOptions:{auto from=state.focus==Focus::Confirmation?options::Origin::Confirmation:state.focus==Focus::Memory?options::Origin::Memory:options::Origin::Other;state.focus=Focus::Options;options::focus_enter(state.opts,state.values,from,callbacks());break;}
    case E::FocusParent:options::focus_leave(options::Origin::Other,callbacks());state.focus=Focus::Title;break;
    case E::OptionsVisible:state.opts.visible=e.a!=0;break;
    case E::ConfirmationVisible:state.opts.confirmation_visible=e.a!=0;break;
    case E::ConfigureConfirmation:case E::Begin2D:case E::End2D:break;
    case E::Sound:if(state.audio.play(e.a)<0)record_issue(__func__,__LINE__);break;
    case E::SetClassVolume:if(!state.audio.set_class_volume(e.a,e.value))record_issue(__func__,__LINE__);break;
    case E::SetOutputMode:state.audio.set_output_mode(e.a);break;
    case E::BattlePlay:
        if(!battle_driver){record_issue(__func__,__LINE__);break;}
        state.battle_boundary=battle_music::play(state.battle,state.battle_stream,e.a,0x300,battle_control());break;
    case E::BattleStop:case E::BattleStopNow:
        if(battle_driver)state.battle_boundary=battle_music::battle_stop(state.battle,state.battle_stream,0x300);break;
    case E::BattleProcess:
        state.battle_boundary=battle_music::battle_process(state.battle,0x300);break;
    case E::BattleUnload:
        state.battle_boundary=battle_music::unload(state.battle,0x300);break;
    case E::MemoryError:
        memory::save_start(state.memory);
        options::memory_created(state.opts,callbacks());
        options::memory_focus_sender(callbacks());break;
    case E::MemoryErrorMode:if(e.a!=1)record_issue(__func__,__LINE__);break;
    case E::FocusMemorySender:options::focus_leave(options::Origin::Memory,callbacks());state.focus=Focus::Memory;break;
    case E::AddMemoryChild:break;
    case E::RemoveMemoryChild:state.memory.active=false;break;
    default:record_issue(__func__,__LINE__);break; // No fabricated audio or platform success.
    }
}
int storage_status(void*){return state.storage.status(nullptr,state.storage.context);}
int storage_session(void*){return options::same_session(state.session,state.storage);}
int play_status(void*){state.play_report.status_queried=true;return state.play_report.status_result=storage_status(nullptr);}
int play_session(void*){state.play_report.session_queried=true;return state.play_report.session_result=storage_session(nullptr);}
play::MemoryCallbacks play_memory_callbacks(){return {storage_status,storage_session,play_memory_draw,play_memory_complete,nullptr};}
void play_memory_begin(int x,int y,int mode,void*){
    if(x!=320||y!=236||mode!=4){record_issue(__func__,__LINE__);return;}
    play::memory_start(state.play_memory);state.focus=Focus::PlayMemory;
    state.play_report.boundary=RuntimePlayBoundary::MemoryErrorActive;
}
template<std::size_t N> bool notice_widen(std::uint16_t(&out)[N],const char* in){
    // This adapter intentionally supports the original disc-English strings.
    // NTGUI's separate PF/UTF-8 font path is not used by SETUP NoticeWnd.
    for(std::size_t i=0;i<N;++i){
        const auto c=static_cast<unsigned char>(in[i]);
        if(c>127)return false;
        out[i]=c;if(!c)return true;
    }
    return false;
}
template<std::size_t N> bool notice_narrow(char(&out)[N],const std::uint16_t* in,std::size_t owned_units){
    if(!in)return false;
    for(std::size_t i=0;i<N&&i<owned_units;++i){
        if(in[i]>127)return false;
        out[i]=char(in[i]);if(!in[i])return true;
    }
    return false;
}
void play_notice_effect(const notice::Effect&e,void*){
    using K=notice::Kind;auto&w=state.windows[10];
    switch(e.kind){
    case K::Init:w.x=e.x;w.y=e.y;w.width=e.width;w.lines=e.rows;w.margin=18;break;
    case K::CloseImmediate:w.open=false;w.opacity=0;break;
    case K::OpenGradual:w.open=true;break;
    case K::SetTitle:
        if(!notice_narrow(w.title_text,e.text,32)){state.notice_adapter_boundary=notice::Boundary::InvalidText;break;}
        w.direct_title=true;w.margin=24;break;
    case K::DrawWindow:draw_window(w);break;
    case K::TextBox:{char text[256];const auto capacity=e.text==state.play_notice.scratch?64u:256u;
        if(!notice_narrow(text,e.text,capacity)){state.notice_adapter_boundary=notice::Boundary::InvalidText;break;}
        text_box(w,text,e.x,e.y,e.width,e.rows,unsigned(e.flags),unsigned(e.color));break;}
    case K::ResetPulse:w.pulse=state.now;break;
    case K::ParentMessage:
        if(e.message!=0x133){state.notice_adapter_boundary=notice::Boundary::MissingService;break;}
        // Original splash clears its notice flags before SetFocus(title).
        // The separate configuration child visibility is preserved.
        // Notice lost-focus and title gained-focus handlers have no side effects.
        state.play_gate.notice_visible=false;
        state.focus=Focus::Title;break;
    case K::Sound:startup_sound(e.sound,nullptr);break;
    case K::Begin2D:case K::End2D:break;
    }
}
bool play_notice_lines(const std::uint16_t* text,int width,int& lines,void*){
    char original[256];
    if(!notice_narrow(original,text,256)){state.notice_adapter_boundary=notice::Boundary::InvalidText;return false;}
    lines=text_box(state.windows[10],original,0,0,width,256,unsigned(-1),0,true);return true;
}
notice::Services play_notice_callbacks(){return {play_notice_effect,play_notice_lines,nullptr};}
bool play_notice_configure(const play::Notice& n,void*){
    state.notice_adapter_boundary=notice::Boundary::None;
    if(n.mode!=0){state.notice_adapter_boundary=notice::Boundary::MissingService;return false;}
    char body[768];std::uint16_t wide_title[128],wide_body[768];
    const int length=n.second_word?std::snprintf(body,sizeof body,"%s\n\n%s",word(n.first_word),word(n.second_word)):
        std::snprintf(body,sizeof body,"%s",word(n.first_word));
    if(length<0||std::size_t(length)>=sizeof body||!notice_widen(wide_title,word(n.title_word))||!notice_widen(wide_body,body)){
        state.notice_adapter_boundary=notice::Boundary::InvalidText;return false;
    }
    return notice::configure(state.play_notice,{wide_title,128},{wide_body,768},n.x,n.y,n.width,play_notice_callbacks())&&
        state.notice_adapter_boundary==notice::Boundary::None;
}
bool play_notice_focus(void*){
    if(!notice::show(state.play_notice))return false;
    state.focus=Focus::PlayNotice;
    return notice::focus_gained(state.play_notice,play_notice_callbacks())&&state.notice_adapter_boundary==notice::Boundary::None;
}
void draw_play_notice(){
    if(!state.play_gate.notice_visible)return;
    std::uint16_t ok[128];
    if(!notice_widen(ok,word(0x312))||!notice::draw(state.play_notice,{ok,128},play_notice_callbacks())||
       state.notice_adapter_boundary!=notice::Boundary::None){
        state.play_report.boundary=RuntimePlayBoundary::PlayNoticeUnavailable;record_issue(__func__,__LINE__);
    }
}
play::ScanResult play_scan(play::ConfigurationList& out,void*){
    out={};++state.network_queries;
    const auto r=network_reader->query();
    return {r.completed&&r.boundary==network_index::ReadBoundary::None,r.original_result};
}
void attempt_play(){
    ++state.play_report.attempts;state.play_report.status_queried=state.play_report.session_queried=false;
    state.play_report.status_result=state.play_report.session_result=-1;
    state.play_report.boundary=RuntimePlayBoundary::Idle;
    const play::Callbacks c={state.storage_report.attached?play_status:nullptr,state.storage_report.attached?play_session:nullptr,
        network_reader?play_scan:nullptr,play_memory_begin,play_notice_configure,nullptr,play_notice_focus,nullptr,nullptr};
    const auto result=play::gate(state.play_gate,c);
    if(result==play::Result::Done)return;
    state.play_report.boundary=result==play::Result::MissingStatus?RuntimePlayBoundary::StorageUnavailable:
        result==play::Result::MissingScanner?RuntimePlayBoundary::NetworkScannerUnavailable:
        result==play::Result::ScanUnavailable?RuntimePlayBoundary::NetworkIndexUnavailable:
        result==play::Result::MissingEffects?RuntimePlayBoundary::PlayNoticeUnavailable:RuntimePlayBoundary::UnsupportedGate;
    record_issue(__func__,__LINE__);
}
memory::Callbacks memory_callbacks(){return {storage_status,storage_session,memory_draw,memory_complete,nullptr};}
int storage_save(const options::GameOptions& values,void*){
    if(preparation_adapter){
        state.storage_report.last_save_result=preparation_adapter->save_options();
        state.storage_report.domain_guard=preparation_adapter->report().boundary!=startup_adapter::Boundary::None;
        return state.storage_report.last_save_result;
    }
    options::blob_update(state.blob,values);
    state.storage_report.last_save_result=state.storage.write("game.opt",state.blob.bytes,sizeof(state.blob.bytes),state.storage.context);
    return state.storage_report.last_save_result;
}
options::Callbacks callbacks(){return {option_effect,option_draw,
    state.storage_report.attached?storage_status:nullptr,
    state.storage_report.attached?storage_session:nullptr,
    state.storage_report.attached?storage_save:nullptr,nullptr};}
struct InputHost {
    const RuntimeInput& in;
    InputFocus focus(){return state.focus==Focus::None?InputFocus::None:state.focus==Focus::Title?InputFocus::Title:InputFocus::Other;}
    int read_keyboard(KeyEvent& e){if(!in.keyboard_events||!in.keyboard_count)return 0;e=in.keyboard_events[0];return 1;}
    bool read_pad(OriginalPadSample& p){if(!in.pad_read_ok)return false;p=in.pad;return true;}
    void effect(const TitleEffect&e){switch(e.kind){
      case TitleEffectKind::ResetTickPulse:state.title_pulse=state.now;break;
      case TitleEffectKind::Sound:if(state.audio.play(e.value)<0)record_issue(__func__,__LINE__);break;
      case TitleEffectKind::OptionsVisible:state.opts.visible=e.value!=0;break;
      case TitleEffectKind::FocusOptions:state.focus=Focus::Options;options::focus_enter(state.opts,state.values,options::Origin::Other,callbacks());break;
      case TitleEffectKind::PlayGate:++state.play_report.requests;state.play_report.memory_completion=-1;attempt_play();break;
      // Network Setup still requires SETUP's actual program handoff.
      default:record_issue("title.network_setup_handoff",__LINE__,int(e.kind));break;}}
    void other_key_event(const KeyEvent&e){
      if(state.focus==Focus::PlayNotice){if(e.pressed&&(!notice::key_down(state.play_notice,e.key,play_notice_callbacks())||state.notice_adapter_boundary!=notice::Boundary::None)){state.play_report.boundary=RuntimePlayBoundary::PlayNoticeUnavailable;record_issue(__func__,__LINE__);}return;}
      if(state.focus==Focus::StartupMemory){if(e.pressed){const auto c=preparation_adapter?preparation_adapter->callbacks():startup_memory::Services{};if(!startup_memory::key(state.startup_memory,e.key,c))record_issue(__func__,__LINE__);}return;}
      if(state.focus==Focus::PlayMemory){if(e.pressed&&!play::memory_key(state.play_memory,e.key,play_memory_callbacks()))record_issue(__func__,__LINE__);return;}
      if(state.focus==Focus::Controller){if(e.pressed)startup::controller_notice_key_down(state.controller,e.key,controller_callbacks());else startup::controller_notice_key_up(state.controller);return;}
      if(state.focus==Focus::Legal){if(e.pressed)startup::legal_key(state.legal,e.key,legal_callbacks());return;}
      if(state.focus==Focus::Eula){if(e.pressed)startup::eula_key_down(state.eula,e.key,0x300,eula_callbacks());else startup::eula_key_up(state.eula);return;}
      if(!e.pressed)return;
      if(state.focus==Focus::Memory){memory::save_key(state.memory,e.key,memory_callbacks());}
      else if(state.focus==Focus::Confirmation){
        // Hosts without a storage attachment retain the unsupported boundary;
        // attached hosts use actual session/read/write/flush results.
        if(!state.storage_report.attached&&(e.key==0x0d||e.key==0x86)&&state.opts.confirmation_selection==0){record_issue(__func__,__LINE__);return;}
        options::confirmation_key_down(state.opts,state.values,e.key,callbacks());
      }else options::key_down(state.opts,state.values,0x300,e.key,callbacks());}
};
std::int32_t rng(void*){return original_rand(state.rng);}
void battle_event(const battle_music::Event&e,void*){
    if(e.kind==battle_music::Event::Kind::Flush){state.audio.send(true,battle_transport());return;}
    ui_audio::Command c{};c.id=e.command;c.count=e.count;
    if(e.command==13){std::memcpy(c.words,e.name,sizeof e.name);c.words[8]=e.parameter;}
    else c.words[0]=e.parameter;
    state.audio.queue_stream(c); // The source ignores admission failure.
}
battle_music::Services battle_control(){return {battle_event,rng,nullptr};}
ui_audio::CommandResult battle_command(const ui_audio::Command&c,bool blocking,bool first,void*){
    using R=ui_audio::CommandResult;
    if(!battle_driver)return R::Failed;
    if(c.id==13){
        char path[32];std::memcpy(path,c.words,sizeof path);
        if(!std::memchr(path,0,sizeof path))return R::Failed;
        if(blocking){if(!battle_driver->play(path))return R::Failed;}
        else if(first&&!battle_driver->request_play(path))return R::Failed;
        if(battle_driver->report().boundary!=battle_stream::DriverBoundary::None)return R::Failed;
        if(battle_driver->play_pending())return R::Pending;
    }else if(c.id==14){
        if(blocking){if(!battle_driver->stop())return R::Failed;}
        else if(first)battle_driver->request_stop();
        if(battle_driver->report().boundary!=battle_stream::DriverBoundary::None)return R::Failed;
        if(battle_driver->stop_pending())return R::Pending;
    }else if(c.id==15){if(!state.battle_player.set_volume(c.words[0]&0xffff))return R::Failed;}
    else return R::Failed;
    return battle_driver->report().boundary==battle_stream::DriverBoundary::None?R::Done:R::Failed;
}
ui_audio::StreamServices battle_transport(){
    ui_audio::StreamServices s;
    s.process=[](void*){
        state.battle_stream.music_class_volume=state.audio.class_volume(1);
        state.battle_boundary=battle_music::process_status(state.battle_stream,state.audio.transport().reported_bgm?1u:0u,battle_control());
    };
    s.command=battle_command;s.file_open=[](void*){return battle_driver&&battle_driver->actual_file_open();};return s;
}
float sine(float x,void*){return std::sin(x);}
void animation_emit(const AnimationDrawCommand&c,void*){state.render->blit(c.resourceHash,c.dstX,c.dstY,c.srcX,c.srcY,c.width,c.height,c.alpha,c.flags|(c.materialQuad?4u:0u),0,0,c.blend);}
AnimationCallbacks animation_callbacks(){return {rng,sine,animation_emit,nullptr,nullptr,nullptr};}
} // namespace
void runtime_initialize(std::uint32_t seed){
    if(!runtime_detach_battle()){record_issue(__func__,__LINE__);return;}
    if(!runtime_detach_preparation()){record_issue(__func__,__LINE__);return;}
    if(!runtime_detach_network()){record_issue(__func__,__LINE__);return;}
    reset_value_in_place(state);state.title.ready=true;state.animation=animation_cold_start();
    original_srand(state.rng,seed);animation_reset(state.animation,animation_callbacks());
    // Actual Frontiers fallback defaults, not a claimed loaded user save.
    state.values=options::source_defaults(0x300);
    options::blob_defaults(state.blob,0x300);
    // SETUP state2 installs/focuses title, starts its fade, then0x403868 queues
    // splash music. Options leaves it playing; unported handoffs cannot teardown.
    state.audio.start_title_music();
    fade_initialize(state.fade,1,0);fade_set(state.fade,1,0);fade_set(state.fade,0,0.5f);
    Renderer r(background,640);r.clear();r.blit(0xb42188d3u,0,0,0,0,512,512,1,0,0,0,0);r.blit(0xafa5d446u,320,0,0,0,512,512,1,0,0,0,0);
}
void runtime_set_clock(std::int64_t(*now)(void*),void* context){state.clock=now;state.clock_context=context;}
void runtime_begin_startup(std::uint32_t seed,std::int64_t now,bool controller_present){
    runtime_initialize(seed);if(preparation_adapter||battle_driver||network_reader)return;state.now=now;state.audio=ui_audio::Mixer{};
    state.phase=controller_present?RuntimePhase::Legal:RuntimePhase::Controller;state.focus=controller_present?Focus::Legal:Focus::Controller;state.title.ready=false;
    fade_initialize(state.fade,0,now);
    startup::eula_initialize(state.eula,int(startup_assets::eula_line_count()));
    if(controller_present)startup::legal_focus(state.legal,legal_callbacks());
    else startup::controller_notice_focus(state.controller,controller_callbacks());
}
RuntimePhase runtime_phase(){return state.phase;}
RuntimePhase runtime_advance_startup(std::int64_t now){
    state.now=now;
    if(state.focus==Focus::None){
        if(state.phase==RuntimePhase::Controller){state.phase=RuntimePhase::Legal;state.focus=Focus::Legal;startup::legal_focus(state.legal,legal_callbacks());}
        else if(state.phase==RuntimePhase::Legal){state.phase=RuntimePhase::Eula;state.focus=Focus::Eula;startup::eula_focus(state.eula,eula_callbacks());}
        else if(state.phase==RuntimePhase::Eula)state.phase=RuntimePhase::Movie;
    }
    return state.phase;
}
bool runtime_finish_movie(std::int64_t now){
    if(state.phase!=RuntimePhase::Movie)return false;
    if(!runtime_detach_battle())return false;
    state.now=now;state.phase=RuntimePhase::Title;state.focus=Focus::Title;state.title=TitleInputState{};state.title.ready=false;
    state.startup_title=startup_title::State{};state.startup_memory=startup_memory::State{};state.startup_child_registered=false;
    state.title_pulse=now;state.pad=PadEdgeCache{};state.opts=options::State{};state.memory=memory::SaveError{};
    state.play_gate=play::State{};state.play_memory=play::MemoryState{};state.play_notice=notice::State{};
    state.notice_adapter_boundary=notice::Boundary::None;
    for(auto&w:state.windows)w=WindowState{};
    state.animation=animation_cold_start();animation_reset(state.animation,animation_callbacks());
    state.audio=ui_audio::Mixer{};state.audio.set_output_mode(state.values.sound_output!=0);
    fade_initialize(state.fade,1,now);fade_set(state.fade,1,0);fade_set(state.fade,0,0.5f);state.audio.start_title_music();
    return true;
}
int runtime_attach_storage(const options::StorageIO& io,std::int64_t now){
    if(preparation_adapter)return -1;
    state.storage_report={options::complete(io),false,-1,-1,-1};
    if(!state.storage_report.attached)return -1;
    state.storage=io;
    state.storage_report.session_result=options::begin_session(state.session,io,now);
    return load_options_from_storage(true);
}
int runtime_attach_preparation(preparation::Backend& backend,const startup_adapter::RuntimeServices& supplied){
    if(preparation_adapter)return -1;
    preparation_backend=&backend;preparation_runtime=supplied;
    startup_adapter::RuntimeServices callbacks;
    if(supplied.time)callbacks.time=[](void*){return preparation_runtime.time(preparation_runtime.context);};
    if(supplied.time_valid)callbacks.time_valid=[](void*){return preparation_runtime.time_valid(preparation_runtime.context);};
    callbacks.memory_complete=startup_memory_complete;
    preparation_adapter=::new(startup_adapter_bytes) startup_adapter::Adapter(backend,&state.blob,&state.values,&state.session,callbacks);
    state.storage=preparation_adapter->storage_io();
    state.storage_report={options::complete(state.storage),false,-1,-1,-1};
    const auto loaded=preparation_adapter->load_options(0x300,0);
    state.storage_report.load_result=loaded;
    state.storage_report.domain_guard=preparation_adapter->report().boundary!=startup_adapter::Boundary::None;
    state.title.ready=false;state.startup_title=startup_title::State{};
    return loaded;
}
bool runtime_detach_preparation(){
    if(!preparation_adapter)return true;
    if(!preparation_backend->close())return false;
    preparation_adapter->~Adapter();preparation_adapter=nullptr;preparation_backend=nullptr;
    preparation_runtime={};state.storage={};state.storage_report.attached=false;
    return true;
}
RuntimePreparationReport runtime_preparation_report(){
    const auto b=preparation_backend?preparation_backend->report():preparation::Report{};
    const auto a=preparation_adapter?preparation_adapter->report():startup_adapter::Report{};
    return {preparation_adapter!=nullptr,state.title.ready,state.startup_memory.active,state.startup_child_registered,b.pending,a.session_committed,
        state.startup_title.counter,state.startup_memory.node,int(state.startup_memory.boundary),int(state.startup_title.boundary),int(a.boundary),int(b.boundary),int(state.startup_view_boundary),int(b.stage),b.error,
        int(state.startup_title.copy.native),state.startup_title.copy.external_copy_enforced};
}
bool runtime_attach_network(network_index::Reader& reader){
    if(network_reader)return false;
    network_reader=&reader;return true;
}
bool runtime_detach_network(){
    if(!network_reader)return true;
    if(!network_reader->close())return false;
    network_reader=nullptr;return true;
}
RuntimeNetworkReport runtime_network_report(){
    const auto r=network_reader?network_reader->report():network_index::ReadReport{};
    const auto& n=state.play_notice;const auto& w=state.windows[10];
    return {network_reader!=nullptr,r.queried,r.completed,r.absent,network_reader&&network_reader->owns_handle(),
        state.network_queries,r.error,r.close_error,r.bytes,int(r.boundary),int(r.count_boundary),r.type0_count,r.original_result,
        n.configured,state.play_gate.notice_visible&&n.visible,state.focus==Focus::PlayNotice,
        int(state.notice_adapter_boundary==notice::Boundary::None?n.boundary:state.notice_adapter_boundary),
        n.rows,n.selection,w.margin,window_height(w)};
}
namespace {
int load_options_from_storage(bool apply_audio){
    if(!state.storage_report.attached)return -1;
    if(preparation_adapter){
        state.storage_report.load_result=preparation_adapter->load_options(0x300,0);
        state.storage_report.domain_guard=preparation_adapter->report().boundary!=startup_adapter::Boundary::None;
        if(apply_audio){state.audio.set_class_volume(0,state.values.fx_volume);state.audio.set_class_volume(1,state.values.music_volume);state.audio.set_output_mode(state.values.sound_output!=0);}
        return state.storage_report.load_result;
    }
    state.storage_report.domain_guard=false;
    std::uint8_t data[sizeof(state.blob.bytes)]{};
    const int result=state.storage.read("game.opt",data,sizeof(data),state.storage.context);
    state.storage_report.load_result=options::blob_load_result(state.blob,data,result,0x300,0);
    auto loaded=options::blob_fields(state.blob);
    if(!options::fields_in_supported_domain(loaded,0x300)){
        // Authored bounds guard for corrupt but magic-valid input. Original Load
        // has no such validation; keep this deviation visible to the caller.
        state.storage_report.domain_guard=true;
        options::blob_defaults(state.blob,0x300);loaded=options::blob_fields(state.blob);
    }
    state.values=loaded;
    if(apply_audio){
        state.audio.set_class_volume(0,loaded.fx_volume);
        state.audio.set_class_volume(1,loaded.music_volume);
        state.audio.set_output_mode(loaded.sound_output!=0);
    }
    return state.storage_report.load_result;
}
}
RuntimeIssues runtime_issues(){return state.issues;}
RuntimeStorageReport runtime_storage_report(){return state.storage_report;}
RuntimePlayReport runtime_play_report(){auto r=state.play_report;r.memory_state=state.play_memory.active?state.play_memory.node:0;return r;}
const char* runtime_play_boundary_name(RuntimePlayBoundary b){switch(b){
    case RuntimePlayBoundary::Idle:return "idle";
    case RuntimePlayBoundary::StorageUnavailable:return "storage_unavailable";
    case RuntimePlayBoundary::MemoryErrorActive:return "memory_error_active";
    case RuntimePlayBoundary::NetworkScannerUnavailable:return "network_scanner_unavailable";
    case RuntimePlayBoundary::StartupPreparationUnavailable:return "startup_preparation_unavailable";
    case RuntimePlayBoundary::UnsupportedGate:return "unsupported_gate";
    case RuntimePlayBoundary::NetworkIndexUnavailable:return "network_index_unavailable";
    case RuntimePlayBoundary::PlayNoticeUnavailable:return "play_notice_unavailable";
    }return "unknown";
}
options::GameOptions runtime_options(){return state.values;}
ui_audio::Mixer& runtime_audio(){return state.audio;}
battle_stream::Player& runtime_battle_player(){return state.battle_player;}
bool runtime_attach_battle(battle_stream::Driver&driver){
    if(battle_driver)return false;
    battle_driver=&driver;state.battle.scene=state.battle.device=true;return true;
}
bool runtime_detach_battle(){
    if(!battle_driver)return true;
    if(!battle_driver->cleanup())return false;
    // Joining the external worker precedes abandoning its queued commands and
    // resetting modeled SPU storage. A later attachment cannot resume old work.
    state.audio.cancel_transport();reset_value_in_place(state.battle_player);
    state.battle_stream=battle_music::Stream{};state.battle=battle_music::Battle{};
    state.battle_boundary=battle_music::Boundary::None;battle_driver=nullptr;return true;
}
bool runtime_service_battle(bool vblank){
    if(!battle_driver)return true;
    if(!(vblank?battle_driver->on_vblank():battle_driver->service_io()))return false;
    return state.audio.service(battle_transport());
}
RuntimeBattleReport runtime_battle_report(){
    const auto d=battle_driver?battle_driver->report():battle_stream::DriverReport{};
    const auto t=state.audio.transport();
    const bool pending_read=battle_driver&&battle_driver->read_pending();
    return {battle_driver!=nullptr,battle_driver&&battle_driver->actual_file_open(),state.battle_player.active(),pending_read,
        battle_driver&&battle_driver->play_pending(),battle_driver&&battle_driver->stop_pending(),t.busy,t.faulted,t.reported_bgm,
        int(d.phase),int(d.boundary),int(d.file.code),int(state.battle_boundary),state.battle.track,state.battle_stream.fade_direction,
        state.battle_stream.fade,state.audio.class_volume(1),d.full_reads,d.transfers,d.key_ons,d.key_offs,d.eofs,d.vblanks,d.stop_requests,d.stop_acks,t.batches,t.busy_flushes,
        state.battle_player.next_byte(0),state.battle_player.next_byte(1),d.file.error,d.file.bytes,state.battle_player.faulted()};
}
RuntimeReport runtime_frame(const RuntimeInput& in,std::int64_t elapsed,std::uint32_t* pixels,unsigned stride){
    render_profile::reset_frame();
    state.now=elapsed;Renderer render(pixels,stride);state.render=&render;
    // SETUP FUN_00401658 flushes the sound device before the UI manager's
    // current input/draw pass. This frame's newly queued sounds flush next frame.
    const auto transport=battle_transport();state.audio.process(battle_driver?&transport:nullptr);
    if(state.audio.transport().faulted){
        // Native adapter failures are an explicit stop boundary. Do not accept
        // this frame's input/save actions after a synchronous service failed.
        record_issue(__func__,__LINE__);state.render=nullptr;
        return {state.frames,0,0,state.unsupported,state.title.selection,state.opts.tab,state.opts.visible,0,state.fade.value,state.phase,state.eula.scroll,state.eula.selection,state.eula.notice_active};
    }
    InputHost host{in};dispatch_title_input(state.title,state.pad,host);
    if(state.phase!=RuntimePhase::Title){
        render.clear(0);
        if(state.phase==RuntimePhase::Legal)startup::legal_frame(state.legal,legal_callbacks());
        else if(state.phase==RuntimePhase::Eula)startup::eula_frame(state.eula,eula_callbacks());
        else if(state.phase==RuntimePhase::Controller)startup::controller_notice_frame(state.controller,controller_callbacks());
        ++state.frames;state.render=nullptr;
        return {state.frames,render.commands,render.missing,state.unsupported,state.title.selection,state.opts.tab,state.opts.visible,0,state.fade.value,state.phase,state.eula.scroll,state.eula.selection,state.eula.notice_active};
    }
    // SETUP performs deferred child removal and startup readiness before its
    // Begin2D/background/labels. Play's retry remains after the title labels.
    if(preparation_adapter||!state.title.ready){
        if(!startup_title::frame(state.startup_title,startup_title_callbacks()))record_issue(__func__,__LINE__);
        state.title.ready=state.startup_title.ready!=0;
    }
    if(state.focus!=Focus::Title)state.title_pulse=state.now;
    {render_profile::Scope scope(render_profile::Part::BackgroundCopy);
    for(unsigned y=0;y<448;++y)std::memcpy(pixels+y*stride,background+y*640,640*sizeof(std::uint32_t));}
    animation_step(state.animation,true,15,animation_callbacks());
    TitleLayout layout;make_title_layout(state.title.selection,state.now-state.title_pulse,1,layout);
    for(const auto&l:layout.labels)render.text(l.text,l.x,l.y,(l.red<<16)|(l.green<<8)|l.blue,1,true);
    for(const auto&a:layout.arrows)render.ui(a.ui_texture_id,a.x,a.y,a.alpha,a.flags);
    // Original splash retries Play after its labels, not inside the memory
    // completion callback. Preserve this frame boundary and focus ordering.
    if(state.play_gate.memory_stage==2){state.play_gate.memory_stage=0;attempt_play();}
    if(state.opts.visible)options::frame(state.opts,state.values,0x300,state.focus==Focus::Options,-1,callbacks());
    if(state.opts.confirmation_visible)options::draw_confirmation(state.opts,callbacks());
    draw_play_notice();
    if(state.memory.active)memory::save_frame(state.memory,memory_callbacks());
    if(state.play_memory.active&&!play::memory_frame(state.play_memory,play_memory_callbacks()))record_issue(__func__,__LINE__);
    draw_startup_memory();
    render.fade(fade_advance(state.fade,state.now));
    ++state.frames;state.render=nullptr;
    return {state.frames,render.commands,render.missing,state.unsupported,state.title.selection,state.opts.tab,state.opts.visible,state.startup_memory.active?state.startup_memory.node:state.memory.active?state.memory.node:0,state.fade.value,state.phase,state.eula.scroll,state.eula.selection,state.eula.notice_active};
}
} // namespace eqoa_frontend
