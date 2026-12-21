"""Alternate between the reviewed 06f actor path and an exact SSE1 variant."""
from boot.stage import substitute as sub
from span_trial import between


def vector_pose(src,variant):
    reference=between(src,'static void vertex_pose(','#include "posed_vertices.h"')
    start=reference.index('    Axes pos=')
    end=reference.index('    pose_store(v,pos,normal);')
    code="""// Keep unrounded model position and normal in separate SSE1 registers.
// The shared table and emitted stream retain their exact packed formats.
typedef struct {Axes p,n;} ActorAxes;
static inline __attribute__((always_inline)) ActorAxes actor_axes(const PackedVertex *src,const Draw *call){
"""+reference[start:end]+"""    return (ActorAxes){pos,normal};
}
static inline __attribute__((always_inline)) ActorAxes span_axes(const PackedVertex *in,const Draw *d,
                                                               const SkinRange *shared,unsigned id){
    if(!shared)return actor_axes(in,d);
    unsigned slot=shared->at+id;
    if(has_pose[slot]){
        // Two 16-byte loads, both strictly inside the 24-byte slot.
        Axes pos=pose_row(shared_results[slot].xyz);
        Axes tail=pose_row(shared_results[slot].xyz+2);
        POSED_COUNT(2);
        return (ActorAxes){pos,__builtin_shufflevector(tail,tail,1,2,3,0)};
    }
    ActorAxes v=actor_axes(in,d);
    pose_store(shared_results+slot,v.p,v.n);
    has_pose[slot]=1;
    POSED_COUNT(1);
    return v;
}
"""
    return code


def candidate(src,mode):
    body=between(src,'static int prepare_actor_span(','// Start an independent model')
    if mode not in ('skin1','skin2','skin3'):raise ValueError(mode)
    decl=vector_pose(src,mode)
    old=between(body,'                Vertex v;','                if(!front){')
    body=sub(body,old,"""                ActorAxes v=span_axes(in,d,shared,id);
                Axes pos=v.p[0]*r0+v.p[1]*r1+v.p[2]*r2+r3;
                Axes n=v.n[0]*r0+v.n[1]*r1+v.n[2]*r2;
""")
    body=sub(body,"""                    pose_store(&v,pos,n);
                    vertex_light(&v,in,d);
                    __builtin_memcpy(dst,&v,24);""","""                    Vertex lit;
                    pose_store(&lit,pos,n);
                    vertex_light(&lit,in,d);
                    __builtin_memcpy(dst,&lit,24);""")
    if mode=='skin2':
        # One calculation site for misses and unshared gear.
        old=between(decl,'    if(!shared)return actor_axes(in,d);','        // Two 16-byte loads')
        decl=sub(decl,old,"""    unsigned slot=shared?shared->at+id:0;
    if(shared&&has_pose[slot]){
""")
        decl=sub(decl,'    pose_store(shared_results+slot,v.p,v.n);',
                 '    if(!shared)return v;\n    pose_store(shared_results+slot,v.p,v.n);')
    if mode=='skin3':
        body=sub(body,'                if(point||light!=0xff000000u){',
            '''                if(light!=0xff000000u||(point&&lighting.lights!=1)){''')
        body=sub(body,'                }else{\n                    // Preserve the scalar dot',"""                }else if(point){
                    // One local light. Preserve the original order of
                    // normalization, directional and radial contributions.
                    const SceneLight *a=lighting.point;
                    Axes dot=n*sun_dir,square=n*n;
                    float inv=1.f/shade_root(shade_floor(.000001f,square[0]+square[1]+square[2]));
                    float direct=shade_floor(0,(dot[0]+dot[1]+dot[2])*inv)*(65025.f*(1.f/65025.f));
                    Axes color=ambient+sun*direct;
                    Axes diff=pose_xyz(a->pos)-pos,terms=diff*n;
                    float facing=terms[0]+terms[1]+terms[2];
                    if(facing>0){
                        Axes squared=diff*diff;
                        float d2=squared[0]+squared[1]+squared[2];
                        if(d2>0&&d2*a->inverse*a->inverse<1){
                            float power=facing*inv*(1.f/shade_root(d2)-a->inverse);
                            color+=pose_xyz(a->color)*power;
                        }
                    }
                    pose_store(dst,pos,color);
                }else{
                    // Preserve the scalar dot""")
    return decl,body


def compare(src,mode):
    start='static int prepare_actor_span('
    old=between(src,start,'// Start an independent model')
    decl,new=candidate(src,mode)
    prefix='static __attribute__((noinline)) int '
    old_arm=sub(old,start,prefix+'reference_actor_span(')
    new_arm=sub(new,start,prefix+'trial_actor_span(')
    call=old[:old.index('    unsigned n=')]+"""    if(refresh_method)return trial_actor_span(d,shared,s,place,span,base);
    return reference_actor_span(d,shared,s,place,span,base);
}
"""
    return sub(src,old,decl+old_arm+new_arm+call)
