// Included inside the archived movie_play after validating callbacks,
// acquiring stereo output and presenting the initial black screen.
using namespace frontiers;
using Result=eqoa_movie::StreamResult;
auto m=frontiers_startup;
m[Magic]=0x42544d31;
m[Phase]=2;
std::uint32_t frame_start=h.now_ms(h.context);
Cadence clock{frame_start};
const bool paired=output_60hz();
unsigned hold=0;
std::uint32_t previous_blank=0;
bool prepared=false,stage_ok=false;
unsigned decode_ms=0,convert_ms=0;
Result result=Result::Progress;
auto prepare=[&](std::uint32_t since){
    result=s.step(s.context,p.packet_budget);
    prepared=true;
    if(result!=Result::Frame)return;
    const auto decoded=h.now_ms(h.context);
    decode_ms=decoded-since;
    stage_ok=h.stage_video(h.context,s.frame(s.context));
    convert_ms=h.now_ms(h.context)-decoded;
};
auto next_picture=[&](){prepare(h.now_ms(h.context));};
for(;;){
    if(!r.pump())return r.finish(MovieEnd::TransportError,nullptr);
    if(!prepared)prepare(frame_start);
    prepared=false;
    const auto step=result;
    if(step==Result::Error)return r.finish(MovieEnd::SourceError,"movie source failed");
    if(step==Result::End)return r.finish(MovieEnd::Completed,"movie ended; audio reset without tail drain");
    if(step==Result::AudioFull){h.idle(h.context);continue;}
    if(step==Result::Progress)continue;
    m[MovieDecode]=decode_ms;
    high(MovieMaxDecode,m[MovieDecode]);
    maximum(r.report.max_decode_ms,m[MovieDecode]);
    if(!stage_ok)
        return r.finish(MovieEnd::TransportError,"video conversion failed");
    m[MovieStage]=convert_ms;
    high(MovieMaxStage,m[MovieStage]);
    maximum(r.report.max_stage_ms,m[MovieStage]);

    // Both first PES timestamps are 3920/90000. Prime the interleaved
    // stream before starting the common clock. Initial disk/decoder setup
    // must not consume the time allotted to the first pictures.
    if(!r.report.frames){
        if(s.read_ahead && s.read_ahead(s.context,p.packet_budget)==Result::Error)
            return r.finish(MovieEnd::SourceError,"movie pre-roll failed");
        frame_start=clock.epoch=h.now_ms(h.context);
        m[MovieEpoch]=frame_start;
    }
    if(!r.pump(true))return r.finish(MovieEnd::TransportError,nullptr);
    if(r.report.audio_started && !m[MovieAudioStart])m[MovieAudioStart]=h.now_ms(h.context);
    for(;;){
        if(s.read_ahead && s.read_ahead(s.context,p.packet_budget)==Result::Error)
            return r.finish(MovieEnd::SourceError,"movie read-ahead failed");
        if(!r.pump())return r.finish(MovieEnd::TransportError,nullptr);
        if(hold || clock.ready(h.now_ms(h.context),r.report.frames+1))break;
        h.idle(h.context);
    }

    const bool visible=r.report.frames>=8; // recovered SETUP pre-roll
    // stage_video has copied the YUV data to private RGB. Release the
    // decoder's reference exactly once, before attempting the next step.
    if(!s.consume_frame(s.context))return r.finish(MovieEnd::SourceError,"video consume failed");
    const auto begin=h.now_ms(h.context);
    frontiers_buffers[0]=visible?r.report.frames+1:0;
    // Submit the copy as soon as the decode finishes. The display handler
    // holds the queued picture until its deadline, even across a wrap.
    if(paired && visible){
        frontiers_flip.target=hold?previous_blank+hold:count_blanks()+1u;
        if(hold){
            ++frontiers_deadlines[hold-1];
            if(frontiers_due(count_blanks(),frontiers_flip.target))++frontiers_deadlines[hold+2];
        }
        frontiers_flip.pending=1;
    }
    // While the previous submission waits for its intended refresh, do
    // at most one decoder step. Queueing and retiring the Xbox frame still
    // happen on the original path. PAL and the eight blanks stay serial.
    if(paired&&visible)movie_work.set(next_picture);
    const bool ok=h.present_video(h.context,visible);
    movie_work={};
    frontiers_buffers[0]=0;
    if(!ok)return r.finish(MovieEnd::TransportError,"video presentation failed");
    ++r.report.frames;
    if(visible)++r.report.visible_frames;
    const auto now=h.now_ms(h.context);
    const auto cycle=std::uint32_t(now-frame_start);
    maximum(r.report.max_cycle_ms,cycle);
    r.report.total_cycle_ms+=cycle;
    frame_start=now;
    const auto queued=h.audio_status(h.context).queued;
    const auto status=presentation_status();
    m[Tick]=now;
    m[MovieElapsed]=now-clock.epoch;
    m[MovieFrames]=r.report.frames;
    m[MoviePresent]=now-begin;
    m[MovieQueued]=queued;
    m[MovieAudio]=unsigned(r.report.audio_frames);
    m[MovieCopy]=status.last_copy_ms;
    m[MovieWait]=status.last_wait_ms;
    high(MovieMaxPresent,m[MoviePresent]);
    high(MoviePeak,cycle);
    if(r.report.audio_started && !queued)++m[MovieEmpty];
    const auto due=Cadence::due(r.report.frames);
    const auto position=clock.position(now);
    if(position>due)high(MovieMaxDelay,position-due);
    if(position>due+17u)++m[MovieOverdue];
    clock.track(now,m[MovieAudio],queued);
    if(paired&&visible){
        if(hold && frontiers_fields[1]!=frontiers_flip.target){
            ++frontiers_deadlines[6];
            if(hold==2)++frontiers_deadlines[7];
        }
        previous_blank=frontiers_fields[1];
        hold=clock.hold(now,r.report.frames);
    }
    m[ClockCorrection]=unsigned(clock.correction);
    if(r.skip())return r.finish(MovieEnd::Skipped,"original movie skip key after picture presentation");
}
