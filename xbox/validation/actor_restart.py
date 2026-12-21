"""Compare fresh instances with and without a second read of identical animation metadata."""
from pathlib import Path
from boot.stage import substitute as sub
import shutil
HERE=Path(__file__).resolve().parent

SELECT='''    const unsigned char *resident=nullptr;
    // Only the immutable file contents are shared. Every instance reparses
    // its own buffer so no clip, marker or pose points into a reused slot.
    for(const auto &other:pool)if(other.model==m&&other.animated){
        resident=other.info;
        break;
    }
'''
LOAD='''    bool load(unsigned now,const unsigned char *resident){
        if(!model->anim_size||model->anim_size>sizeof info)return false;
        if(resident){
            if(resident!=info)memcpy(info,resident,model->anim_size);
        }else if(!media_meta(model,info,sizeof info))return false;'''


def candidate(code,trial=False):
    code=sub(code,'''    bool load(unsigned now){
        if(!media_meta(model,info,sizeof info))return false;''',LOAD)
    selection=SELECT
    if trial:
        code='extern "C" unsigned meta_mode;\n'+code
        selection=sub(selection,'    for(const auto &other:pool)','    if(meta_mode)for(const auto &other:pool)')
    # Select before overwriting the recycled slot. The previous occupant
    # can itself be a valid source if it had exactly the same model.
    code=sub(code,'    old->id=c.instance;',selection+'    old->id=c.instance;')
    return sub(code,'old->animated=old->load(clock_ms);','old->animated=old->load(clock_ms,resident);')


def prepare(work,folder,mode):
    file=work/'actors.cpp'
    file.write_text(candidate(file.read_text(),True))
    f=work/'scene_replay.inc'
    code=f.read_text()
    if mode=='cost':
        # Keep the common 14 x 32 timing record layout and use a distinct
        # magic word and filename. Two methods, ABBA BAAB repeated.
        body=(HERE/'read_probe.inc').read_text()
        body=body.replace('disk_trial','meta_trial').replace('transfer_test','meta_test')
        body=body.replace('0x31545344','0x31414D58').replace('read_variant','meta_mode')
        body=sub(body,'void trial_empty_world();','')
        body=sub(body,'    trial_empty_world();','')
        body=sub(body,'0,1,3,2,1,2,0,3,2,3,1,0,3,0,2,1','0,1,1,0,1,0,0,1,0,1,1,0,1,0,0,1')
        body='// Actor table reload time in the world field of the common layout.\n'+body[body.index('#include "frame_counts.h"'):]
        code=code[:code.index('    if(hit(X)){selected=')]+code[code.index('    if(!loaded){'):]
        code=sub(code,'    actors_begin(tick,','    if(meta_trial.done<14*32)actors_clear();\n    actors_begin(tick,')
        code=sub(code,'    scene_phase(4);','    scene_phase(4);meta_test::open();')
        code=sub(code,'    scene_phase(5);','    meta_test::close(selected);scene_phase(5);')
        code=sub(code,'    scene_phase(9);','    scene_phase(9);meta_test::advance(selected,loaded);')
    elif mode=='pictures':
        body='extern "C" { unsigned meta_mode; }\n'
        code=sub(code,'    actors_begin(tick,','    actors_clear();meta_mode=selected&1;\n    actors_begin(tick,')
    else:raise ValueError(mode)
    f.write_text(sub(code,'static void compare_scene(',body+'\nstatic void compare_scene('))
