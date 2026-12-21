#include "movie_xbox.hpp"
#include "movie_debug.hpp"
#include "audio_output.hpp"
#include "presentation.hpp"
#include "xbox_pad.hpp"
#include "run_log.hpp"
#include "test_observer.hpp"
#include "nt_file_api.hpp"
#include "../native/movie_color_frame.hpp"
#include "../movie_source/audio_evidence/movie_audio.hpp"
#include <windows.h>
#include <cstring>
namespace eqoa_runtime_xbox {
namespace {
eqoa_movie::Stream stream;
alignas(16) std::int16_t gained_pcm[1024*2];
struct Context {
    HANDLE file;std::uint32_t* pixels;
    bool read_seen=false,step_seen=false,frame_seen=false,stage_seen=false,present_seen=false;
    unsigned blanks=0;
    AudioResult audio_release=AudioResult::Ok;
};
int read_file(void*p,std::uint8_t*data,unsigned size){
    auto& c=*static_cast<Context*>(p);const bool first=!c.read_seen;c.read_seen=true;
    if(first)run_log("MOVIE_READ_FIRST_BEGIN requested=%u",size);
    DWORD count=0;
    if(!ReadFile(c.file,data,size,&count,nullptr)){
        const DWORD error=GetLastError();run_log("MOVIE_READ_FAILED requested=%u error=%lu",size,static_cast<unsigned long>(error));return -1;
    }
    if(first)run_log("MOVIE_READ_FIRST_END received=%lu",static_cast<unsigned long>(count));
    return int(count);
}
bool blank(void*p){
    auto& c=*static_cast<Context*>(p);auto* pixels=c.pixels;
    const unsigned index=++c.blanks;
    if(index==1)run_log("MOVIE_INITIAL_BLANK_BEGIN");
    std::memset(pixels,0,640*448*sizeof(*pixels));
    const auto result=presentation_submit(pixels,640,2000);
    if(index==1||result!=PresentationResult::Ok)run_log("MOVIE_BLANK_RESULT index=%u result=%s",index,presentation_result_name(result));
    return result==PresentationResult::Ok;
}
bool stage(void*p,const eqoa_movie::YuvFrame& f){
    auto& c=*static_cast<Context*>(p);const bool first=!c.stage_seen;c.stage_seen=true;
    if(first)run_log("MOVIE_STAGE_FIRST_BEGIN width=%u height=%u",f.width,f.height);
    if(f.width!=640||f.height!=448||f.chroma_width!=320||f.chroma_height!=224||
       !f.planes[0]||!f.planes[1]||!f.planes[2]){run_log("MOVIE_STAGE_INVALID_FRAME");return false;}
    if(!eqoa_frontend::movie_color::ipu_csc_frame_640x448(f.planes[0],f.planes[1],f.planes[2],c.pixels))return false;
    if(first)run_log("MOVIE_STAGE_FIRST_END");
    return true;
}
MovieSource instrumented_source(Context& c){return {
    [](void*p,unsigned budget){
        auto& c=*static_cast<Context*>(p);const bool first=!c.step_seen;c.step_seen=true;
        if(first)run_log("MOVIE_FIRST_DECODE_BEGIN packet_budget=%u",budget);
        const auto result=stream.step(budget);
        if(first||result==eqoa_movie::StreamResult::Error)
            run_log("MOVIE_STEP_RESULT code=%d packets=%lu bytes=%llu error=%s",int(result),
                static_cast<unsigned long>(stream.stats().packets),static_cast<unsigned long long>(stream.stats().bytes),stream.error());
        if(result==eqoa_movie::StreamResult::Frame&&!c.frame_seen){
            c.frame_seen=true;run_log("MOVIE_FIRST_DECODE_END packets=%lu bytes=%llu",static_cast<unsigned long>(stream.stats().packets),static_cast<unsigned long long>(stream.stats().bytes));
            run_log_memory("first_decoded_frame");
        }
        return result;
    },
    [](void*)->const eqoa_movie::YuvFrame&{return stream.frame();},
    [](void*){return stream.consume_frame();},
    [](void*,const std::int16_t*& pcm){return stream.audio_peek(pcm);},
    [](void*,unsigned n){return stream.audio_consume(n);},
    [](void*){stream.close();},&c,
    [](void*,unsigned n){const auto result=stream.prefetch(n);if(result==eqoa_movie::StreamResult::Error)run_log("MOVIE_PREFETCH_FAILED error=%s",stream.error());return result;}
};}
MovieHost callbacks(Context& c){return {
    [](void*,unsigned cap){
        run_log("MOVIE_AUDIO_PREPARE_BEGIN capacity=%u",cap);
        const auto result=audio_output_open(cap);
        run_log("MOVIE_AUDIO_PREPARE_END result=%s",audio_result_name(result));return result==AudioResult::Ok;
    },
    [](void*){const auto s=audio_output_status();return MovieAudioStatus{s.open,s.paused,s.software_queued_frames,s.queue_capacity_frames};},
    [](void*,const std::int16_t* input,unsigned count){
        if(count>1024)return MovieQueue::Failed;
        for(unsigned i=0;i<count*2;++i)gained_pcm[i]=eqoa_frontend::movie_audio::dry_pcm_sample(input[i]);
        const auto r=audio_output_queue(gained_pcm,count);
        if(r!=AudioResult::Ok&&r!=AudioResult::QueueFull)run_log("MOVIE_AUDIO_QUEUE_FAILED result=%s",audio_result_name(r));
        return r==AudioResult::Ok?MovieQueue::Accepted:(r==AudioResult::QueueFull?MovieQueue::Full:MovieQueue::Failed);
    },
    [](void*){run_log("MOVIE_AUDIO_START_BEGIN");const auto result=audio_output_pause(false);run_log("MOVIE_AUDIO_START_END result=%s",audio_result_name(result));return result==AudioResult::Ok;},
    [](void*p){
        run_log("MOVIE_AUDIO_RELEASE_BEGIN timeout_ms=500");auto&c=*static_cast<Context*>(p);c.audio_release=audio_output_close(500);
        const auto status=audio_output_status();run_log("MOVIE_AUDIO_RELEASE_END result=%s completions=%lu analog_descriptors=%lu digital_descriptors=%lu elapsed_ms=%lu faulted=%d",audio_result_name(c.audio_release),
            static_cast<unsigned long>(status.fence_completions),static_cast<unsigned long>(status.fence_analog_descriptors),
            static_cast<unsigned long>(status.fence_digital_descriptors),static_cast<unsigned long>(status.fence_elapsed_ms),status.faulted?1:0);
    },blank,stage,
    [](void*p,bool visible){
        auto&c=*static_cast<Context*>(p);const bool first=!c.present_seen;c.present_seen=true;
        if(first)run_log("MOVIE_PRESENT_FIRST_BEGIN visible=%d",visible?1:0);
        const bool ok=visible?presentation_submit(c.pixels,640,2000)==PresentationResult::Ok:blank(p);
        if(ok)observer_movie_frame(visible);
        if(first||!ok)run_log("MOVIE_PRESENT_RESULT first=%d ok=%d",first?1:0,ok?1:0);
        return ok;
    },
    [](void*)->std::uint32_t{
        // Original movie callback uses held pad values. This platform has no
        // keyboard driver; Escape remains available in the coordinator API.
        pad_poll();eqoa_frontend::OriginalPadSample pad;
        if(!pad_read(pad))return 0;
        return (pad.component[16]!=0.0f?MovieStart:0u)|(pad.component[6]!=0.0f?MovieCross:0u);
    },
    [](void*){return std::uint32_t(GetTickCount());},
    [](void*){Sleep(1);},&c};}
}
MovieReport movie_play_file(const char*path,std::uint32_t*pixels,const MoviePolicy& policy){
    if(!path||!*path||!pixels||policy.queue_chunk_frames>1024)return {};
    // Main has already completed the UI logical close. Reusing the persistent
    // device here avoids a second HAL reset/interrupt registration.
    run_log("MOVIE_FILE_OPEN_BEGIN path=%s",path);
    Context c{nt_file_open(path,GENERIC_READ,FILE_SHARE_READ,OPEN_EXISTING),pixels};
    if(c.file==INVALID_HANDLE_VALUE){const DWORD error=GetLastError();run_log("MOVIE_FILE_OPEN_FAILED error=%lu",static_cast<unsigned long>(error));MovieReport r;r.end=MovieEnd::SourceError;r.detail="movie file open failed";return r;}
    run_log("MOVIE_FILE_OPEN_END");
    run_log_memory("before_decoder_open");
    run_log("MOVIE_DECODER_OPEN_BEGIN");
    if(!stream.open({read_file,&c})){run_log("MOVIE_DECODER_OPEN_FAILED error=%s",stream.error());CloseHandle(c.file);MovieReport r;r.end=MovieEnd::SourceError;r.detail="movie decoder startup failed";return r;}
    run_log("MOVIE_DECODER_OPEN_END");
    auto report=movie_play(instrumented_source(c),callbacks(c),policy);
    if(report.end==MovieEnd::InvalidArgument)stream.close();
    if(c.audio_release!=AudioResult::Ok){report.end=MovieEnd::TransportError;report.detail="persistent audio release failed";}
    if(!CloseHandle(c.file)){report.end=MovieEnd::SourceError;report.detail="movie file close failed";}
    run_log("MOVIE_BINDING_RETURN result=%d detail=%s",int(report.end),report.detail);
    movie_debug_report(report);
    return report;
}
}
