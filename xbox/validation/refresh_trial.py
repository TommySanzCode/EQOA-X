"""Private renderer and pbkit copy for a sequential, per-refresh ownership check."""
from pathlib import Path
from build import SDK
from boot.stage import substitute as sub
import shutil
import hashlib

HERE=Path(__file__).resolve().parent

# Generated for the Xbox renderer only. Use local elapsed rendering time
# outside the field's own blank wait and command reset. Near the two-blank
# cadence, avoid pushing work into the next display slot.
PREVIOUS='    if(!field||!was_field||now_vbl-began<2)now_vbl=pb_wait_for_vbl();'
BALANCED='''    static unsigned started;
    // Reuse an elapsed refresh only when the last scene left enough room
    // for the GPU to finish. Long frames keep the two-refresh guard.
    unsigned period=pace_start-started<=21u?1u:2u;
    if(!field||!was_field||now_vbl-began<period)now_vbl=pb_wait_for_vbl();'''


# Never write PCRTC_START or spin in the deferred handler. On a late VBL
# only the ISR is allowed to arm the next address. Give this same queued
# picture one more opportunity, then return to pbkit's existing release.
CONFIRM='''// PRIVATE DISPLAY TRIAL. The interrupt already selects the address.
// A delayed handler may have serviced a GPU completion first, or may
// itself discover a pending retrace with no preceding display write.
static int allow_display_release(int next)
{
    static unsigned retry;
    if (refresh_method && pb_running && !pb_debug_screen_active && !retry &&
        (VIDEOREG(PCRTC_START)&0x03ffffffu) !=
        (pb_FBAddr[pb_BackBufferIndex[next]]&0x03ffffffu)) {
        retry=1;
        return 0;
    }
    retry=0;
    return 1;
}

'''


def delayed_release(source):
    marker='static void pb_vbl_handler(void)'
    source=sub(source,marker,CONFIRM+marker)
    return sub(source,'if (pb_BackBufferbReady[next]==1)',
               'if (pb_BackBufferbReady[next]==1 && allow_display_release(next))')


def pace(source,mode,trial=True):
    if mode=='acquired':
        source=sub(source,'    acquire_target();','    acquire_target();\n    if(refresh_method&&field)began=pb_get_vbl_counter();')
        mode='early'
    if mode=='confirm':new=PREVIOUS
    elif mode=='early':
        new=PREVIOUS.replace('began<2','began<1')
    elif mode=='balanced':
        new=BALANCED
        source=sub(source,'    acquire_target();','    acquire_target();\n    started=GetTickCount();')
    else:raise ValueError(mode)
    if trial:
        call='    if(current)current->before=now_vbl;\n'
        new=call+new.replace('began<1','began<(refresh_method?1u:2u)').replace('began<period','began<(refresh_method?period:2u)')
    return sub(source,PREVIOUS,new)


def prepare(work,folder,mode='early'):
    for name in ('refresh_probe.h','refresh_probe.inc'):
        for dst in (work,folder):shutil.copyfile(HERE/name,dst/name)
    turn=mode.endswith('turn')
    if turn:mode=mode[:-4]
    materials=mode.endswith('details')
    if materials:mode=mode.removesuffix('details')
    colors=mode.endswith('color')
    if colors:mode=mode.removesuffix('color')+'guard'
    photograph=mode.endswith('photo')
    if photograph:mode=mode.removesuffix('photo')
    after_warm=mode.endswith('survey')
    if after_warm:mode=mode.removesuffix('survey')+'guard'
    guard=mode.endswith(('guard','safe'))
    if guard:mode=mode.replace('safe','reset').replace('guard','bank')
    late=mode.endswith('bank')
    if late:mode=mode[:-4]+'auditreset'
    reset_scroll=mode.endswith('reset')
    if reset_scroll:mode=mode[:-5]
    skin_test=mode.startswith('skin')
    pages=mode.startswith('pages')
    fixed=skin_test or pages
    command_test=mode.startswith('send') or fixed
    if command_test:
        import command_trial
        command_trial.probe(work,folder,'send2' if fixed else mode)
        if pages:
            import page_trial
            page_trial.install(work,folder,mode.removesuffix('audit'))
            if mode.endswith('audit'):
                import page_pixels
                page_pixels.install(work,folder,late,photograph)
            if guard:
                import index_guard
                index_guard.install(work,folder,late)
        if fixed:
            # Same 128-word queue as 06f, with counters enabled.
            cmd=work/'command_stream.h'
            cmd.write_text(sub(cmd.read_text(),'if(refresh_method&&total+128u<=','if(0&&total+128u<='))
    if reset_scroll:
        # The short motion fixture rewinds simulation time at the start of
        # every block. Rewind the accumulated material clocks with it.
        h=work/'refresh_probe.inc'
        h.write_text(sub(h.read_text(),'    refresh_method=(selected&1)',
                   '    if(frame%REFRESH_BLOCK==0)memset(scroll_table,0,sizeof scroll_table);\n    refresh_method=(selected&1)'))
        shutil.copyfile(h,folder/h.name)
    # Keep the same ISR and swap queue. Inside the VBL DPC, record the
    # scanout address, next requested buffer and current CPU draw surface.
    path=SDK/'lib/pbkit/pbkit.c'
    source=path.read_text()
    original=hashlib.sha256(path.read_bytes()).hexdigest()
    marker='    next=pb_BackBufferNxtVBL;'
    body=marker+'''
    if(refresh_probe.on){
        unsigned index=refresh_probe.events;
        if(index<REFRESH_BLANKS){
            volatile RefreshEvent *e=refresh_probe.history+index;
            e->blank=pb_vbl_counter;
            e->front=VIDEOREG(PCRTC_START)&0x03ffffffu;
            e->expected=pb_BackBufferbReady[next]?
                pb_FBAddr[pb_BackBufferIndex[next]]&0x03ffffffu:0;
            e->writing=refresh_probe.writing;
            refresh_probe.events=index+1;
        }else refresh_probe.overflow=1;
    }'''
    if late:body=sub(body,'if(refresh_probe.on)','if(refresh_storage&&refresh_probe.on)')
    trace=sub(source,marker,body)
    if command_test:
        if original!='07323e1b5e7c3f3206868ed0b6b91ed3afe445bfc571d628fbd3bceedbba3e2a':
            raise ValueError('Wrong pbkit version')
        trace=command_trial.driver(trace,work)
    if mode in ('confirm','queue','guarded','acquired'):
        trace=delayed_release(trace)
        if mode in ('queue','guarded'):mode='early' if mode=='queue' else 'balanced'
    (work/'observed_pbkit.c').write_text('#include "refresh_probe.h"\n'+trace)
    (folder/'pbkit-input.sha256').write_text(original+'\n')
    m=work/'Makefile'
    t=m.read_text()
    if command_test:
        t=sub(t,'$(CURDIR)/frontiers_display.obj: CFLAGS += -I$(NXDK_DIR)/lib/pbkit\n','')
    m.write_text(sub(t,'include $(NXDK_DIR)/Makefile',
                     '$(CURDIR)/observed_pbkit.obj: CFLAGS += -I$(NXDK_DIR)/lib/pbkit\ninclude $(NXDK_DIR)/Makefile'))
    f=work/'video.c'
    t=sub(f.read_text(),'void video_begin(','#include "refresh_probe.inc"\nvoid video_begin(')
    if command_test:
        unchanged=PREVIOUS.replace('began<2','began<1')
        t=sub(t,unchanged,'    if(current)current->before=now_vbl;\n'+unchanged)
    else:t=pace(t,mode)
    if skin_test:
        from skin_trial import compare
        t=compare(t,mode)
    t=sub(t,'    profile_buffer(0);','    profile_buffer(0);refresh_record_target();')
    t=sub(t,'    profile_buffer(1);','    profile_buffer(1);'+('if(refresh_storage)' if late else '')+'refresh_probe.writing=0;')
    if colors:
        import channel_trial
        f.write_text(t)
        channel_trial.install(work,folder)
        t=f.read_text()
    if materials:
        if not late:raise ValueError('Expected an RGB diagnostic')
        t=sub(t,'static unsigned drawing_mesh;', (HERE/'trace_materials.inc').read_text()+'\nstatic unsigned drawing_mesh;')
        t=sub(t,'    unordered+=hash;', '''    trace_material(materials_seen-1,hash,kind,s->offset,tests,tint,format,wrap,filter,rgba);
    unordered+=hash;''')
    f.write_text(t)
    f=work/'scene_replay.inc'
    t='#include "refresh_probe.h"\n'+f.read_text()
    t=t[:t.index('    if(hit(X)){selected=')]+t[t.index('    if(!loaded){'):]
    t=sub(t,'    video_begin(&view,tick,clear);','    refresh_open(selected);\n    video_begin(&view,tick,clear);')
    t=sub(t,'    scene_phase(9);','''    scene_phase(9);
    refresh_close();
    unsigned next=refresh_probe.done/(4*REFRESH_BLOCK);
    if(next<REFRESH_VIEWS&&next!=selected){selected=next;loaded=false;}''')
    if turn:
        from motion_trial import install
        t=install(t)
    if after_warm:
        t=sub(t,'    scene_phase(0);','    if(!warm&&!prepare_refresh()){frontiers_stage[6]=99;return;}\n    scene_phase(0);')
    elif late:t=sub(t,'    g.tick=now;','    if(!prepare_refresh()){frontiers_stage[6]=99;return;}\n    g.tick=now;')
    f.write_text(t)
