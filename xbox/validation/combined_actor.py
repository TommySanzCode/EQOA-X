"""Measure complete warm actor drawing with the 06d and 06e paths in the same run."""
from pathlib import Path
import re
from boot.stage import substitute as sub
from reviewed import checked_06d
from span_trial import between

def old_names(code):
    old=('pose_store','transform','vertex_pose','pose_vertex','light_span','prepare_actor_span')
    return re.sub(r'\b('+'|'.join(old)+r')\(',r'previous_\1(',code)

def prepare(work):
    base=checked_06d()
    video=work/'video.c'
    current=video.read_text()
    before=(base/'video.c').read_text()
    previous=between(before,'static inline void pose_store(','static inline Axes pose_axes(')
    previous+=between(before,'static inline void transform(','#include "posed_vertices.h"')
    share=(base/'posed_vertices.h').read_text()
    previous+=share[share.index('static inline void pose_vertex('):]+'\n'
    previous+=between(before,'static inline void light_span(','// Start an independent model')
    previous=old_names(previous)
    begin='void draw_model(const Draw *call){'
    end='// Generated sprite, shadow and effect tables'
    left=between(before,begin,end)
    right=between(current,begin,end)
    support=between(right,'    unsigned actor_steps=0;','    unsigned active_span=')
    patch=between(right,'                if(actor_steps)pass=actor_texture_pass(', '                if(shell)extra')
    mark='                if(shell)extra'
    direct='    unsigned active_span='
    main=previous
    for n in range(4):
        # Bit 0 chooses the complete new vertex path and early LOD check.
        # Bit 1 switches the character filter on the otherwise identical call.
        draw=right if n&1 else old_names(left)
        if n==1:
            draw=sub(sub(draw,patch,''),support,'')
        if n==2:
            draw=sub(sub(draw,direct,support+direct),mark,patch+mark)
        main+=sub(draw,begin,'static __attribute__((noinline)) void draw_choice_'+str(n)+'(const Draw *call){')
    main+=begin+'''
    switch(call->kind==MEDIA_ACTOR?arm:3){
    case 0:draw_choice_0(call);break;
    case 1:draw_choice_1(call);break;
    case 2:draw_choice_2(call);break;
    default:draw_choice_3(call);break;
    }
}
'''
    video.write_text(sub(current,right,main))
