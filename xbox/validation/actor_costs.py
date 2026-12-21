"""Instrument only a private replay to measure characters, lighting and cache churn."""
from boot.stage import substitute as sub

# All times are unsigned guest tick differences. A frame is published only after
# all its geometry, materials and shadows have been submitted. No per-vertex calls.
FIELDS = """frames players update_ms play_ms sound_ms skeleton_ms models bounds_ms
bind_miss bind_vertices layout_miss layout_indices direct_ms direct_vertices point_vertices
unshared_vertices draws material_ms index_ms fallback_vertices hidden caster_ms model_ms lit_copy_ms""".split()


def prepare(work):
    actors = work/'actors.cpp'
    a = actors.read_text()
    n = len(FIELDS)
    header = f'''#include "frame_counts.h"
extern "C" unsigned actor_cost[{n}];
struct TimeActor {{
    unsigned &bucket, start;
    TimeActor(unsigned &acc) : bucket(acc),start(scene_time_ms()) {{}}
    ~TimeActor() {{bucket+=scene_time_ms()-start;}}
}};
'''
    a = sub(a, '#include "actors.h"', header+'#include "actors.h"')
    a = sub(a,'        shared_poses.remove(skeleton);','''        ++actor_cost[1];
        TimeActor timer(actor_cost[2]);
        shared_poses.remove(skeleton);''')
    a = sub(a,'        if(eqoa_process_plays(&player,(int)cutoff-1))return false;',
            '        {TimeActor t(actor_cost[3]); if(eqoa_process_plays(&player,(int)cutoff-1))return false;}')
    a = sub(a,'        sound_actor(&player,c.pos,c.instance,head->sound,head->gain);',
            '        {TimeActor t(actor_cost[4]); sound_actor(&player,c.pos,c.instance,head->sound,head->gain);}')
    a = sub(a,'        if(!shared_poses.update(model,skeleton,player.bones,head->bones))return false;',
            '        {TimeActor t(actor_cost[5]); if(!shared_poses.update(model,skeleton,player.bones,head->bones))return false;}')
    a = sub(a,'    const Mesh *m=media_mesh(MEDIA_ACTOR,info->offset,info->bytes);',
            '''    ++actor_cost[6];
    TimeActor timer(actor_cost[22]);
    const Mesh *m=media_mesh(MEDIA_ACTOR,info->offset,info->bytes);''')
    a = sub(a,'        if(pose_bounds::bounds(box,info,d)){',
            '        TimeActor timer_bounds(actor_cost[7]); if(pose_bounds::bounds(box,info,d)){')
    a = sub(a,'    const bool visible=on_screen(c,*m,base.scale);',
            '    const bool visible=on_screen(c,*m,base.scale); if(!visible) ++actor_cost[20];')
    a = sub(a,'extern "C" void actors_shadows(){','extern "C" void actors_shadows(){TimeActor timer(actor_cost[21]);')
    actors.write_text(a)

    bounds = work/'actor_bounds.hpp'
    bounds.write_text(sub(bounds.read_text(),'actor=info;bones=count;ready=false;',
                          '++actor_cost[8];actor_cost[9]+=m->vertices;actor=info;bones=count;ready=false;'))
    spans = work/'actor_spans.h'
    spans.write_text(sub(spans.read_text(),'    a->valid=0;',
                         '    ++actor_cost[10]; actor_cost[11]+=m->indices; a->valid=0;'))
    video = work/'video.c'
    v = video.read_text()
    v = sub(v,'volatile unsigned render_pacing[18];',f'''unsigned actor_cost[{n}];
volatile unsigned actor_probe[{n+1}];
volatile unsigned render_pacing[18];''')
    v = sub(v,'    elapsed[1]++;',f'''    actor_cost[0]++;
    actor_probe[0]=0;
    for(unsigned j=0;j<{n};j++)actor_probe[j+1]=actor_cost[j];
    actor_probe[0]=0x31435041;
    elapsed[1]++;''')
    v = sub(v,'    int front=all_in_front(d),point=needs_point_light(d);',
            '''    int front=all_in_front(d),point=needs_point_light(d);
    unsigned probe_start=GetTickCount();''')
    v = sub(v,'    *base=gpu_next-span.lo;', '''    actor_cost[12]+=GetTickCount()-probe_start;
    actor_cost[13]+=count;
    if(point)actor_cost[14]+=count;
    if(!shared)actor_cost[15]+=count;
    unsigned probe_upload=GetTickCount();
    *base=gpu_next-span.lo;''')
    v = sub(v,'    __asm__ __volatile__("sfence" ::: "memory");\n    return 1;',
            '''    __asm__ __volatile__("sfence" ::: "memory");
    actor_cost[23]+=GetTickCount()-probe_upload;
    return 1;''')
    v = sub(v,'''                material(call->kind,pass,o,call->tint,paint);
                draw_short_indices(indices+pass->first,pass->indices,span_base);''',
            '''                ++actor_cost[16];
                unsigned began=GetTickCount();
                material(call->kind,pass,o,call->tint,paint);
                unsigned middle=GetTickCount();
                actor_cost[17]+=middle-began;
                draw_short_indices(indices+pass->first,pass->indices,span_base);
                actor_cost[18]+=GetTickCount()-middle;''')
    v = sub(v,'                    pose_vertex(v,in,call,shared,raw);v->normal[3]=1;',
            '''                    if(call->kind==MEDIA_ACTOR)actor_cost[19]++;
                    pose_vertex(v,in,call,shared,raw);v->normal[3]=1;''')
    video.write_text(v)
