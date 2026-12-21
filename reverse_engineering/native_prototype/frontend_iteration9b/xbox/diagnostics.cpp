#include "diagnostics.hpp"
#include "build_identity.hpp"
#include "run_log.hpp"
#include "game_paths.hpp"
#include "../native/renderer.hpp"
#include <cstdarg>
#include <cstdio>
#include <cstring>
namespace eqoa_runtime_xbox {
namespace {
DiagnosticsSnapshot state{};
bool chord_latched=false,left_held=false,right_held=false,dirty=true;
bool suppressed[20]{};
alignas(16) std::uint32_t pixels[640*448];
char lines[18][128]{};unsigned line_count=0;
RunLogStatus shown_log{};char shown_path[260]{};bool shown_valid=false;
GamePathError shown_path_error=GamePathError::Unavailable;
const char* phase_name(int p){switch(p){case 0:return "Legal";case 1:return "EULA";case 2:return "Movie";case 3:return "Title/Options";case 4:return "Controller";default:return "Unavailable";}}
const char* movie_name(MovieEnd e){switch(e){case MovieEnd::Completed:return "complete";case MovieEnd::Skipped:return "skipped";case MovieEnd::SourceError:return "source error";case MovieEnd::TransportError:return "transport error";default:return "not run";}}
bool same_log(const RunLogStatus&a,const RunLogStatus&b){return a.enabled==b.enabled&&a.records==b.records&&a.bytes==b.bytes&&a.created==b.created&&a.durable==b.durable&&a.limit_reached==b.limit_reached&&a.stage==b.stage&&a.error==b.error&&a.nt_status==b.nt_status&&a.close_error==b.close_error;}
void append(eqoa_frontend::Renderer& r,const char* text){
    // Wrap by actual source-font advances. Long NT paths need no spaces.
    do {
        if(line_count==18)return;
        auto* out=lines[line_count++];unsigned n=0;int width=0;
        while(*text&&n<127){
            const auto c=static_cast<unsigned char>(*text);const auto* g=eqoa_frontend::assets::glyph(c);
            const int advance=g?g->advance:0;
            if(n&&width+advance>592)break;
            out[n++]=*text++;width+=advance;
        }
        out[n]=0;
        if(r.text_width(out)>592)out[0]=0;
    }while(*text);
}
void format(eqoa_frontend::Renderer&r,const char* fmt,...){char text[384];va_list args;va_start(args,fmt);std::vsnprintf(text,sizeof(text),fmt,args);va_end(args);append(r,text);}
void average(char* out,unsigned size,std::uint64_t sum,unsigned count){const auto tenth=count?sum*10/count:0;std::snprintf(out,size,"%llu.%llu",static_cast<unsigned long long>(tenth/10),static_cast<unsigned long long>(tenth%10));}
void render(){
    eqoa_frontend::Renderer r(pixels,640);r.clear();line_count=0;
    format(r,EQOA_BUILD_ID "  DIAGNOSTICS %u/2",state.page+1);
    append(r,"Back+Start: close   Left/Right: change page");
    if(state.page==0){
        format(r,"UI: %s   samples=%u",phase_name(state.phase),state.samples);
        char a[32],b[32];average(a,sizeof(a),state.render_ms,state.samples);average(b,sizeof(b),state.audio_ms,state.samples);
        format(r,"Average render=%s  audio=%s ms",a,b);
        average(a,sizeof(a),state.present_ms,state.samples);average(b,sizeof(b),state.cycle_ms,state.samples);
        format(r,"Average present=%s  cycle=%s ms",a,b);
        const auto rate=state.cycle_ms?std::uint64_t(state.samples)*10000/state.cycle_ms:0;
        format(r,"Cycle-derived rate=%llu.%llu FPS",static_cast<unsigned long long>(rate/10),static_cast<unsigned long long>(rate%10));
        format(r,"Last copy=%lu  wait=%lu  total=%lu ms",static_cast<unsigned long>(state.presentation.last_copy_ms),static_cast<unsigned long>(state.presentation.last_wait_ms),static_cast<unsigned long>(state.presentation.last_total_ms));
        format(r,"Present open=%d  fault=%d  frames=%lu",state.presentation.open?1:0,state.presentation.faulted?1:0,static_cast<unsigned long>(state.presentation.completed_frames));
        format(r,"Movie: %s  frames=%lu",movie_name(state.movie.end),static_cast<unsigned long>(state.movie.frames));
        format(r,"Movie max decode=%lu  stage=%lu ms",static_cast<unsigned long>(state.movie.max_decode_ms),static_cast<unsigned long>(state.movie.max_stage_ms));
        format(r,"Movie max cycle=%lu  visible=%lu",static_cast<unsigned long>(state.movie.max_cycle_ms),static_cast<unsigned long>(state.movie.visible_frames));
        format(r,"Log enabled=%d  durable=%d  stage=%s",shown_log.enabled?1:0,shown_log.durable?1:0,run_log_stage_name(shown_log.stage));
        format(r,"Log error=%lu  NT=%08lx",static_cast<unsigned long>(shown_log.error),static_cast<unsigned long>(shown_log.nt_status));
        format(r,"Image path valid=%d  %s",shown_valid?1:0,game_path_error_name(shown_path_error));
        append(r,"Right: full log path and write status");
        append(r,"UI timing samples freeze while this is open.");
    }else{
        format(r,"Created=%d durable=%d enabled=%d limit=%d",shown_log.created?1:0,shown_log.durable?1:0,shown_log.enabled?1:0,shown_log.limit_reached?1:0);
        format(r,"Stage=%s  error=%lu  close=%lu",run_log_stage_name(shown_log.stage),static_cast<unsigned long>(shown_log.error),static_cast<unsigned long>(shown_log.close_error));
        format(r,"NT status=%08lx  records=%u bytes=%u",static_cast<unsigned long>(shown_log.nt_status),shown_log.records,shown_log.bytes);
        format(r,"Image path valid=%d  %s",shown_valid?1:0,game_path_error_name(shown_path_error));
        append(r,"Actual run-log path:");append(r,*shown_path?shown_path:"(no resolved path)");
    }
    for(unsigned i=0;i<line_count;++i)r.text(lines[i],24,12+int(i)*23,i<2?0x90d8ffu:0xffffffu,1,false);
    dirty=false;
}
}
void diagnostics_reset(){state={};chord_latched=left_held=right_held=false;std::memset(suppressed,0,sizeof(suppressed));dirty=true;line_count=0;shown_log={};shown_path[0]=0;shown_valid=false;shown_path_error=GamePathError::Unavailable;}
void diagnostics_input(eqoa_frontend::OriginalPadSample& sample,bool valid){
    if(!valid)return;
    const bool start=sample.component[16]!=0,back=sample.component[17]!=0;
    const bool left=sample.component[8]!=0,right=sample.component[9]!=0;
    if(!chord_latched&&start&&back){
        state.enabled=!state.enabled;chord_latched=true;dirty=true;
        if(!state.enabled)for(unsigned i=0;i<20;++i)suppressed[i]=sample.component[i]!=0;
    }
    if(state.enabled&&((left&&!left_held)||(right&&!right_held))){state.page^=1;dirty=true;}
    left_held=left;right_held=right;
    if(chord_latched&&!start&&!back)chord_latched=false;
    if(state.enabled){for(float& v:sample.component)v=0;return;}
    for(unsigned i=0;i<20;++i)if(suppressed[i]){if(sample.component[i]==0)suppressed[i]=false;sample.component[i]=0;}
    if(chord_latched)sample.component[16]=sample.component[17]=0;
}
bool diagnostics_enabled(){return state.enabled;}
void diagnostics_record_ui(int phase,std::uint32_t render_ms,std::uint32_t audio_ms,std::uint32_t present_ms,std::uint32_t cycle_ms,const PresentationStatus& p){
    if(state.enabled)return;
    if(state.phase!=phase||state.samples>=60000){state.samples=0;state.render_ms=state.audio_ms=state.present_ms=state.cycle_ms=0;}
    state.phase=phase;++state.samples;state.render_ms+=render_ms;state.audio_ms+=audio_ms;state.present_ms+=present_ms;state.cycle_ms+=cycle_ms;state.presentation=p;dirty=true;
}
void diagnostics_record_movie(const MovieReport& report){state.movie=report;dirty=true;}
const std::uint32_t* diagnostics_pixels(){
    if(!state.enabled)return nullptr;
    const auto log=run_log_status();const auto& paths=game_paths();const char* path=run_log_path();if(!path)path="";
    if(!same_log(log,shown_log)||std::strncmp(path,shown_path,sizeof(shown_path))||shown_valid!=paths.valid||shown_path_error!=paths.error){
        shown_log=log;std::snprintf(shown_path,sizeof(shown_path),"%s",path);shown_valid=paths.valid;shown_path_error=paths.error;dirty=true;
    }
    if(dirty)render();
    return pixels;
}
DiagnosticsSnapshot diagnostics_snapshot(){return state;}
unsigned diagnostics_line_count(){return line_count;}
const char* diagnostics_line(unsigned index){return index<line_count?lines[index]:nullptr;}
}
