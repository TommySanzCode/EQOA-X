#include "movie_player.hpp"
namespace eqoa_runtime_xbox {
namespace {
constexpr unsigned initial_audio_frames=6144;
bool valid(const MovieSource&s,const MovieHost&h,const MoviePolicy&p){
    return s.step&&s.frame&&s.consume_frame&&s.audio_peek&&s.audio_consume&&s.close&&
        h.audio_open&&h.audio_status&&h.audio_queue&&h.audio_start&&h.audio_close&&
        h.blank_video&&h.stage_video&&h.present_video&&h.skip_keys&&h.now_ms&&h.idle&&
        p.queue_capacity_frames>=initial_audio_frames&&p.queue_capacity_frames<=65536&&
        p.queue_chunk_frames>0&&p.queue_chunk_frames<=p.queue_capacity_frames&&
        p.packet_budget>0&&p.packet_budget<=65536&&p.minimum_frame_ms<=1000;
}
unsigned minimum(unsigned a,unsigned b){return a<b?a:b;}
void maximum(std::uint32_t& a,std::uint32_t b){if(b>a)a=b;}
struct Run {
    const MovieSource&s;const MovieHost&h;const MoviePolicy&p;MovieReport report{};
    bool skip(){return (h.skip_keys(h.context)&(MovieEscape|MovieStart|MovieCross))!=0;}
    bool pump(bool allow_start=false){
        // Finite work per loop preserves skip/video service under a fast sink.
        for(unsigned i=0;i<16;++i){
            const auto status=h.audio_status(h.context);
            if(!status.open||status.capacity!=p.queue_capacity_frames||status.queued>status.capacity){
                report.detail="audio device status invalid";return false;
            }
            if(status.paused==report.audio_started){report.detail="audio pause state changed unexpectedly";return false;}
            if(!report.audio_started&&report.audio_frames>=initial_audio_frames){
                if(!allow_start)break;
                if(!h.audio_start(h.context)){report.detail="audio start failed";return false;}
                report.audio_started=true;
            }
            const std::int16_t* pcm=nullptr;const auto available=s.audio_peek(s.context,pcm);
            if(!available||status.queued==status.capacity)break;
            if(!pcm){report.detail="nonempty audio span has no data";return false;}
            auto count=minimum(minimum(available,status.capacity-status.queued),p.queue_chunk_frames);
            if(!report.audio_started)count=minimum(count,initial_audio_frames-unsigned(report.audio_frames));
            const auto result=h.audio_queue(h.context,pcm,count);
            if(result==MovieQueue::Full)break;
            if(result!=MovieQueue::Accepted){report.detail="audio queue failed";return false;}
            if(!s.audio_consume(s.context,count)){report.detail="audio consume failed after accepted queue";return false;}
            report.audio_frames+=count;
            if(allow_start&&!report.audio_started&&report.audio_frames>=initial_audio_frames){
                if(!h.audio_start(h.context)){report.detail="audio start failed";return false;}
                report.audio_started=true;
            }
        }
        return true;
    }
    MovieReport finish(MovieEnd end,const char* detail){
        report.end=end;if(detail)report.detail=detail;
        // FRT3's binding pauses/clears and fences DMA progress while retaining
        // the physical device. Software clear alone does not retire DMA PCM.
        if((end==MovieEnd::Completed||end==MovieEnd::Skipped)&&!h.blank_video(h.context)){
            report.end=MovieEnd::TransportError;report.detail="terminal video blank failed";
        }
        h.audio_close(h.context);s.close(s.context);
        return report;
    }
};
}
MovieReport movie_play(const MovieSource&s,const MovieHost&h,const MoviePolicy&p){
    if(!valid(s,h,p))return {};
    Run r{s,h,p,{}};
    if(!h.audio_open(h.context,p.queue_capacity_frames))return r.finish(MovieEnd::TransportError,"audio open failed");
    if(!h.blank_video(h.context))return r.finish(MovieEnd::TransportError,"initial video blank failed");
    std::uint32_t frame_start=h.now_ms(h.context);
    for(;;){
        if(!r.pump())return r.finish(MovieEnd::TransportError,nullptr);
        const auto step=s.step(s.context,p.packet_budget);
        if(step==eqoa_movie::StreamResult::Error)return r.finish(MovieEnd::SourceError,"movie source failed");
        if(step==eqoa_movie::StreamResult::End)return r.finish(MovieEnd::Completed,"movie ended; audio reset without tail drain");
        if(step==eqoa_movie::StreamResult::AudioFull){h.idle(h.context);continue;}
        if(step==eqoa_movie::StreamResult::Progress)continue;
        const auto decoded=h.now_ms(h.context);maximum(r.report.max_decode_ms,decoded-frame_start);
        if(!h.stage_video(h.context,s.frame(s.context)))return r.finish(MovieEnd::TransportError,"video conversion failed");
        maximum(r.report.max_stage_ms,h.now_ms(h.context)-decoded);
        // Source loadImage precedes audioSendToIOP/audioStart. Waiting-period
        // pumps may refill the ring but do not move this first-start boundary.
        if(!r.pump(true))return r.finish(MovieEnd::TransportError,nullptr);
        for(;;){
            if(!r.pump())return r.finish(MovieEnd::TransportError,nullptr);
            if(std::uint32_t(h.now_ms(h.context)-frame_start)>=p.minimum_frame_ms)break;
            if(s.read_ahead&&s.read_ahead(s.context,p.packet_budget)==eqoa_movie::StreamResult::Error)
                return r.finish(MovieEnd::SourceError,"movie read-ahead failed");
            if(!r.pump())return r.finish(MovieEnd::TransportError,nullptr);
            h.idle(h.context);
        }
        const bool visible=r.report.frames>=8;
        if(!h.present_video(h.context,visible))return r.finish(MovieEnd::TransportError,"video presentation failed");
        if(!s.consume_frame(s.context))return r.finish(MovieEnd::SourceError,"video consume failed");
        ++r.report.frames;if(visible)++r.report.visible_frames;
        const auto now=h.now_ms(h.context);const auto cycle=std::uint32_t(now-frame_start);
        maximum(r.report.max_cycle_ms,cycle);r.report.total_cycle_ms+=cycle;frame_start=now;
        if(r.skip())return r.finish(MovieEnd::Skipped,"original movie skip key after picture presentation");
    }
}
}
