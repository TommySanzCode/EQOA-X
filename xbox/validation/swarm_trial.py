"""Measure real mesh-header reads and paired images of the particle-only insect model."""
import shutil
import struct
from pathlib import Path
from boot.stage import substitute as sub

HERE=Path(__file__).resolve().parent


def prepare(work,folder,frames):
    if len(frames)!=14 or len(set(frames))!=1:raise ValueError('Need 14 repeated field-0186 views')
    raw=frames[0].read_bytes()
    if struct.unpack_from('<4I',raw,8)!=(186,24,2,178827) or struct.unpack_from('<I',raw,788+15*344+4)[0]!=0x3670482d:
        raise ValueError('Expected the recorded Odus swarm')
    f=work/'media.cpp'
    v=sub(f.read_text(),'namespace {','extern "C" unsigned swarm_reject,swarm_empty,swarm_reads;\nnamespace {')
    v=sub(v,'    if(kind>=MEDIA_FILES||n<sizeof(Mesh)||n>size)return nullptr;',
          '''    if(kind==MEDIA_ACTOR&&n==sizeof(Mesh)){
        swarm_empty++;
        if(swarm_reject)return nullptr;
    }
    if(kind>=MEDIA_FILES||n<sizeof(Mesh)||n>size)return nullptr;''')
    v=sub(v,'    auto *m=reinterpret_cast<Mesh*>(bytes+start);',
          '''    if(kind==MEDIA_ACTOR&&n==sizeof(Mesh))swarm_reads++;
    auto *m=reinterpret_cast<Mesh*>(bytes+start);''')
    f.write_text(v)
    f=work/'effects.cpp'
    v=sub(f.read_text(),'namespace {','''extern "C" void sample_swarm(unsigned,const Surface*,const SpriteQuad*,unsigned,int);
namespace {''')
    if v.count('draw_quads(')!=2:raise ValueError('Unexpected particle code')
    f.write_text(v.replace('draw_quads(', 'sample_swarm('))
    shutil.copyfile(f,folder/f.name)
    f=work/'scene_replay.inc'
    v=sub(f.read_text(),'static void compare_scene(', (HERE/'swarm_probe.inc').read_text()+'\nstatic void compare_scene(')
    v=v[:v.index('    for(unsigned i=0;i<shot.count;i++){')]+(
        '    swarm_test::show(selected);\n    scene_phase(5);\n'+v[v.index('    scene_phase(6);'):])
    f.write_text(v)
