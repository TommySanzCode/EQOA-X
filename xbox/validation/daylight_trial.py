"""Interleave exact per-vertex lighting implementations under actual changing daylight."""
import json
from pathlib import Path
import struct
from boot.stage import substitute as sub
from verified_light import ALIASES, REUSE
from reviewed import checked_06c
from verify_release import digest, check

HERE=Path(__file__).resolve().parent

def lighting_sequence(work,folder,frames):
    # The first field of each group anchors the climate. The camera, poses,
    # point lights and fog stay fixed. Four distinct light samples cycle over
    # the balanced schedule so the static geometry gets relit on every frame.
    sample_ids=((101,105,110,114),(120,124,129,132))
    captures=HERE/'runs/local-kkpz_dwr/pad04/boot-trey2wpe'
    cases=[]
    receipts=[]
    for group in sample_ids:
        lights=[]
        for i in group:
            f=captures/('field-%04d.bin'%i)
            b=f.read_bytes()
            check(len(b)==22808 and struct.unpack_from('<I',b,16)[0]==2,'Need Odus')
            lights.append(struct.unpack_from('<9I',b,424))
            receipts.append(dict(file=f.name,sha256=digest(f)))
        check(len(set(lights))==4,'Repeated light')
        cases.append(lights)
    check(len(frames)==14,'Unexpected camera count')
    for j,frame in enumerate(frames):
        n=int(frame.stem.split('-')[-1])
        check(frame.resolve()==(captures/frame.name).resolve() and (101<=n<=118 if j<7 else 119<=n<=137),
              'Unexpected walk')
    text='static const unsigned sunlight[2][4][9]='+json.dumps(cases).replace('[','{').replace(']','}')+';\n'
    text+='''void apply_sunlight(unsigned index){
    const unsigned *v=sunlight[index>=7][world_seq&3];
    __builtin_memcpy(lighting.ambient,v,12);
    __builtin_memcpy(lighting.sun,v+3,12);
    __builtin_memcpy(lighting.light_dir,v+6,12);
}
'''
    source=work/'video.c'
    code=sub(source.read_text(),'#include "world_cost.inc"\n','#include "world_cost.inc"\n'+text)
    source.write_text(code)
    source=work/'scene_replay.inc'
    code=sub(source.read_text(),'    lighting=shot.weather;','    lighting=shot.weather;\n    apply_sunlight(selected);')
    source.write_text('extern "C" void apply_sunlight(unsigned);\n'+code)
    (folder/'daylight.json').write_text(json.dumps(receipts,indent=2))

def prepare(work,folder,frames):
    lighting_sequence(work,folder,frames)
    path=work/'scenery.inc'
    t=(checked_06c()/'scenery.inc').read_text()
    # The reference map is common to all four arms. All still have all of
    # their unmodified lighting parameters and the same cache footprint.
    t=sub(t,'nv*(sizeof(LitVertex)+sizeof(FixedLight))','nv*(sizeof(LitVertex)+sizeof(FixedLight))+((nv+1)&~1u)*2')
    t=sub(t,'    unsigned *limits=(unsigned*)(inputs+nv);','''    uint16_t *refs=(uint16_t*)(inputs+nv);
    unsigned *limits=(unsigned*)(refs+((nv+1)&~1u));
    static RawLightIndex recent[512];
    memset(recent,0,sizeof recent);''')
    t=sub(t,'    const unsigned *limits=(const unsigned*)(inputs+obj->count);',
          '''    const uint16_t *refs=(const uint16_t*)(inputs+obj->count);
    const unsigned *limits=(const unsigned*)(refs+((obj->count+1)&~1u));''')
    t=ALIASES+t
    t=sub(t,'                light->sun=raw->light[3]*instance[3];',
          '                light->sun=raw->light[3]*instance[3];\n                refs[next]=lighting_source(recent,m,id,raw,next);')
    i=t.index('        for(unsigned j=0;j<obj->count;j++){\n            const FixedLight *v=inputs+j;')
    block=t[i:t.index('        obj->lit=1;',i)]
    cases=[]
    for arm in range(4):
        b=block
        if arm&1:b=sub(b,'            const FixedLight *v=inputs+j;',REUSE+'            const FixedLight *v=inputs+j;')
        if arm&2:b=sub(b,'v->add[k]*(1.f/255.f)','daylight_add[v->add[k]]')
        cases.append('        case '+str(arm)+':{\n'+b+'        }break;\n')
    t='static float daylight_add[511];\n'+sub(t,block,'''        if(!daylight_add[1])for(unsigned i=0;i<511;i++)daylight_add[i]=i*(1.f/255.f);
        switch(arm){
'''+''.join(cases)+'        }\n')
    path.write_text(t)
