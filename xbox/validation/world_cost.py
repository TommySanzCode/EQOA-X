"""Build isolated, interleaved scenery cost experiments from the current renderer."""
import shutil
from pathlib import Path
from boot.stage import substitute as sub

HERE=Path(__file__).resolve().parent

COPY='''    typedef float Vec __attribute__((vector_size(16)));
    LitVertex *dst=(LitVertex*)gpu+gpu_next;
    for(unsigned i=0;i<count;i++){
        Vec lo,hi;
        __builtin_memcpy(&lo,vertices+i,16);
        __builtin_memcpy(&hi,(const unsigned char*)(vertices+i)+16,16);
        __builtin_memcpy(dst+i,&lo,16);
        __builtin_memcpy((unsigned char*)(dst+i)+16,&hi,16);
    }'''
OLD_COPY='    memcpy((LitVertex*)gpu+gpu_next,vertices,count*sizeof *vertices);'
PAIRS='''        for(unsigned i=0;i<take/2;i++){
            uint32_t pair=ix[0]|((uint32_t)ix[1]<<16);
            *p++=pair+both;
            ix+=2;
        }'''
UNROLL='''        unsigned pairs=take/2;
        while(pairs>=4){
            uint32_t x[4];
            __builtin_memcpy(x,ix,sizeof x);
            p[0]=x[0]+both;p[1]=x[1]+both;p[2]=x[2]+both;p[3]=x[3]+both;
            p+=4;ix+=8;pairs-=4;
        }
        while(pairs--){
            uint32_t pair;
            __builtin_memcpy(&pair,ix,4);
            *p++=pair+both;
            ix+=2;
        }'''

def prepare(work,folder,mode):
    """All arms share scene inputs, cache contents, animation and the same video driver."""
    for dst in (work,folder):
        shutil.copyfile(HERE/'world_cost.inc',dst/'world_cost.inc')
    source=work/'video.c'
    code=source.read_text()
    code=sub(code,'void video_begin(','#include "world_cost.inc"\nvoid video_begin(')
    code=sub(code,'    acquire_target();','    acquire_target();world_start();')
    code=sub(code,'    pace_record();','    world_end();pace_record();')
    f=work/'scenery.inc'
    s=f.read_text()
    if mode in ('stream','fixed'):
        code=sub(code,OLD_COPY,'    if(arm&1){\n'+COPY+'\n    }else{\n'+OLD_COPY+'\n    }')
    if mode=='stream':
        s=sub(s,PAIRS,'        if(arm&2){\n'+UNROLL+'\n        }else{\n'+PAIRS+'\n        }')
        s=sub(s,'    __asm__ __volatile__("sfence" ::: "memory");',
              '    if(!(arm&2)||clip||!schedule.enabled)__asm__ __volatile__("sfence" ::: "memory");')
    elif mode=='fixed':
        # The released 06b binary issues two external memcpy calls per nearby
        # vertex, even when each copy is a fixed number of words.
        for begin,end in [('            for(unsigned j=0;j<obj->count;++j){\n                memcpy(&model[j]', '        }else upload_scenery('),
                          ('            for(;j<limits[pass];j++){','\n        }\n    }\n    __asm__')]:
            a=s.index(begin)
            block=s[a:s.index(end,a)]
            if block.count('memcpy(')!=2:raise ValueError('Different inner loop')
            s=sub(s,block,'            if(arm&2){\n'+block.replace('memcpy(','__builtin_memcpy(')+'\n            }else{\n'+block+'\n            }\n')
    elif mode=='sampler':
        # Both arms prepare the eligibility mask on cache miss. Skip both
        # depth and filtering in the two control arms once resident.
        s=sub(s,'    if(obj->base_layers&&schedule.enabled){',
                '    if((arm&1)&&obj->base_layers&&schedule.enabled){')
    elif mode not in ('pose','daylight','span','axes','quad','combined'):raise ValueError(mode)
    source.write_text(code)
    f.write_text(s)
    if mode=='combined':
        import combined_actor
        combined_actor.prepare(work)
    if mode=='pose':
        import pose_trial
        pose_trial.prepare(work,folder)
    if mode in ('span','axes','quad'):
        import span_trial
        span_trial.prepare(work,folder,mode)
