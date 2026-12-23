"""Small port-specific changes to the archived Xbox player and menu loop."""
from pathlib import Path

HERE=Path(__file__).resolve().parent


def movie_unit(work,app,replace):
    movie=(app/'movie_player.cpp').read_text()
    movie='#include "cadence.hpp"\n#include "presentation.hpp"\n'+movie
    movie=replace(movie,'report.end=end;if(detail)report.detail=detail;',
                  'frontiers_startup[frontiers::MovieEnd]=unsigned(end)+1;report.end=end;if(detail)report.detail=detail;')
    pos=movie.index('    std::uint32_t frame_start=h.now_ms(h.context);')
    if not movie.strip().endswith('    }\n}\n}'):raise ValueError('Review player scope')
    (work/'intro.inc').write_bytes((HERE/'intro.inc').read_bytes())
    (work/'movie_player.cpp').write_text(movie[:pos]+'    #include "intro.inc"\n}\n}\n')


def monitor(work,app,main,replace):
    (work/'cadence.hpp').write_bytes((HERE/'cadence.hpp').read_bytes())
    (work/'flip.h').write_bytes((HERE/'flip.h').read_bytes())
    pb=(app/'pbkit_local.c').read_text()
    pb=replace(pb,'static  DWORD           pb_vbl_counter=0;', '''#include "flip.h"
volatile struct frontiers_flip_state frontiers_flip={0,0,0};
static volatile DWORD pb_vbl_counter=0;''')
    pb=replace(pb,'if (pb_BackBufferbReady[next]==1)',
               'if (pb_BackBufferbReady[next]==1 && frontiers_allow(pb_vbl_counter))')
    pb=replace(pb,'if (pb_BackBufferbReady[pb_BackBufferNxtVBL]==1)',
               'if (pb_BackBufferbReady[pb_BackBufferNxtVBL]==1 && frontiers_allow(pb_vbl_counter+1u))')
    pb=replace(pb,'        pb_BackBufferbReady[next]=0;', '''        pb_BackBufferbReady[next]=0;
        frontiers_flip.retired=pb_vbl_counter;
        frontiers_flip.pending=0;''')
    pb=replace(pb,'for(i=0;i<5;i++) pb_BackBufferbReady[i]=0;',
               'memset(pb_BackBufferbReady,0,sizeof(pb_BackBufferbReady));')
    (work/'pbkit_local.c').write_text(pb)
    # The packet parser requests a 4-byte start code, a length and a
    # payload separately. Keep contiguous reads on the same open handle,
    # using the same short-read contract as the original stream reader.
    binding=app/'movie_xbox.cpp'
    text=replace(binding.read_text(),'int read_file(void*p,std::uint8_t*data,unsigned size){',
                 'int read_disc(void*p,std::uint8_t*data,unsigned size){')
    # The controller that confirms the previous screen also drives the film.
    # Keep both skip buttons independent and retain held state across bad reads.
    (app/'movie_input.hpp').write_bytes((HERE/'movie_input.hpp').read_bytes())
    text=replace(text,'    unsigned blanks=0;', '''    unsigned blanks=0;
    frontiers::MovieInput skip;''')
    text=replace(text,'    [](void*)->std::uint32_t{',
                 '    [](void* p)->std::uint32_t{')
    text=replace(text,'        return (pad.component[16]!=0.0f?MovieStart:0u)|(pad.component[6]!=0.0f?MovieCross:0u);',
                 '''        const unsigned held=(pad.component[16]!=0.0f?MovieStart:0u)|(pad.component[6]!=0.0f?MovieCross:0u);
        return static_cast<Context*>(p)->skip.sample(held);''')
    text=replace(text,'    run_log("MOVIE_FILE_OPEN_END");',
                 '''    run_log("MOVIE_FILE_OPEN_END");
    // Sample once before decoder setup so a fresh skip during setup still works.
    callbacks(c).skip_keys(&c);''')
    buffered=replace((HERE/'buffered.inc').read_text(),'int read_file(','int read_sync(')
    text=replace(text,'bool blank(void*p){',buffered+'\n'+(HERE/'read_ahead.inc').read_text()+'\nbool blank(void*p){')
    text=replace(text,'    auto report=movie_play(instrumented_source(c),callbacks(c),policy);',
                 '''    const bool background=disc_queue.start(read_worker,&c);
    auto report=movie_play(instrumented_source(c),callbacks(c),policy);
    disc_queue.stop();
    run_log("DISC_QUEUE active=%d calls=%u waited=%u max_ms=%u",int(background),
            disc_queue.read_count,disc_queue.blocked,disc_queue.max_read_ms);''')
    (app/'disc_queue.hpp').write_bytes((HERE/'disc_queue.hpp').read_bytes())
    binding.write_text('#include "disc_queue.hpp"\n#include "movie_input.hpp"\n'+text)
    # Increase the compressed reserve in the staged Xbox stream only. The
    # file's audio and picture packet lengths and timestamps do not change.
    stream=app.parent/'native/movie_stream.hpp'
    stream.write_text(replace(stream.read_text(),'video_capacity=0x30000,video_packet_capacity=512',
                              'video_capacity=0x100000,video_packet_capacity=1024'))
    main='#include "cadence.hpp"\nextern "C" { volatile std::uint32_t frontiers_startup[32]={},frontiers_buffers[12]={},frontiers_fields[8]={},frontiers_deadlines[8]={}; }\n'+main
    main=replace(main,'const eqoa_runtime_xbox::MoviePolicy policy{};',
                 'const eqoa_runtime_xbox::MoviePolicy policy{32768,1024,64,0};')
    main=replace(main,'FRT8 movie cadence: provisional32ms minimum before actual flip; original500HBlank/even-field timing not established',
                 'Frontiers intro: 30000/1001 fps absolute deadlines, actual scanout confirmation')
    main=replace(main,'const auto phase_before=eqoa_frontend::runtime_phase();','''{
            using namespace frontiers;
            const auto a=eqoa_runtime_xbox::audio_output_status();
            const auto v=eqoa_runtime_xbox::presentation_status();
            auto m=frontiers_startup;
            m[Magic]=0x42544d31; m[Tick]=GetTickCount(); m[Phase]=unsigned(report.phase);
            m[Cycle]=cycle_ms; m[Copy]=v.last_copy_ms; m[Wait]=v.last_wait_ms;
            m[Render]=render_ms; m[Mix]=audio_ms;
            m[AudioQueued]=a.software_queued_frames; m[AudioSubmitted]=unsigned(a.submitted_frames);
            m[Dma]=a.hardware_completions;
            const auto& music=eqoa_frontend::runtime_audio().title_music();
            frontiers_buffers[8]=music.active;
            frontiers_buffers[9]=music.loops;
            frontiers_buffers[10]=music.ticks;
            frontiers_buffers[11]=eqoa_frontend::runtime_audio().statistics().dropped_commands;
        }
        const auto phase_before=eqoa_frontend::runtime_phase();''')
    main=replace(main,'    unsigned chunks=0;', '''    if(audio_started && !status.software_queued_frames)++frontiers_startup[frontiers::AudioLate];
    unsigned chunks=0;''')
    main=main.replace('provisional_UI_timer_ms/movie32ms','UI_timer_ms/movie30000_1001')
    movie_unit(work,app,replace)
    for header in ('native_tv.h','display_format.h'):
        (work/header).write_bytes((HERE.parent/'src'/header).read_bytes())
    presentation=(app/'presentation.cpp').read_text()
    presentation=replace(presentation,'#include <hal/video.h>','#include "native_tv.h"')
    presentation=replace(presentation,'constexpr unsigned width=640, height=480, logical_height=448, viewport_y=16;',
        'constexpr unsigned width=EQOAX_TV_WIDTH, height=EQOAX_TV_HEIGHT, logical_height=EQOAX_FIELD_LINES, viewport_y=EQOAX_TOP_LINE;')
    presentation=replace(presentation,'XVideoSetMode(width,height,32,REFRESH_DEFAULT)','eqoax_open_tv()')
    presentation=replace(presentation,'    while(pb_finished()) {',
                         '    frontiers::buffer(address(back));\n    while(pb_finished()) {')
    presentation=replace(presentation,'while(scanout()!=submitted || pb_busy())',
                         '''frontiers::movie_work.perform();
    while(frontiers_flip.pending || scanout()!=submitted || pb_busy())''')
    presentation=replace(presentation,'    status.last_scanout_address=submitted;',
        '    frontiers::displayed(frontiers_flip.retired);\n    status.last_scanout_address=submitted;')
    (work/'presentation.cpp').write_text('#include "cadence.hpp"\n'+presentation+'''
std::uint32_t frontiers::count_blanks(){return pb_get_vbl_counter();}
bool frontiers::output_60hz(){return XVideoGetMode().refresh==REFRESH_60HZ;}
frontiers::AfterCopy frontiers::movie_work{};
''')
    return main
