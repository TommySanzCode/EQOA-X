"""Isolated actor vertex trials against the byte-reviewed 06d CPU path."""
from pathlib import Path
from boot.stage import substitute as sub
from reviewed import checked_06d


def between(s,start,end):
    begin=s.index(start)
    return s[begin:s.index(end,begin)]


def direct_body(s):
    q=s.index('    unsigned count=0;\n',s.index('static int prepare_actor_span('))
    return s[q:s.index('    if(gpu_next+n>vertex_limit)wait_and_wrap();',q)]


def function(name,body):
    # Keep the branch outside the vertex loop. The fallbacks do not write
    # to GPU memory. Each variant populates exactly the same packed buffer.
    return f"""static __attribute__((noinline)) unsigned {name}(const Draw *d,const Mesh *m,
                   const SkinRange *shared,const float *place,const ActorRun *runs,ActorSpan span,
                   int identity,int front,int point,const float *uv,float du,float dv){{
{body}    return count;
}}
"""


def install(src,decl,loops):
    old=direct_body(src)
    code=decl
    calls=['    unsigned count;','    switch(arm){']
    for i,body in enumerate(loops):
        name='test_span_'+str(i)
        code+=function(name,body)
        calls.append(f'    case {i}:count={name}(d,m,shared,place,runs,span,identity,front,point,uv,du,dv);break;')
    calls.extend(['    default:return 0;','    }','    if(!count)return 0;',''])
    src=sub(src,old,'\n'.join(calls))
    return sub(src,'static int prepare_actor_span(',code+'static int prepare_actor_span(')


def packed_light(s):
    light=between(s,'static inline void light_span(','// Skin and light')
    light=sub(light,'void light_span(', 'void packed_light_span(')
    return sub(light,'    for(unsigned i=0;i<3;i++)n[i]=lighting.ambient[i]+lighting.sun[i]*sun;',
               '''    Axes rgb=pose_xyz(lighting.ambient)+pose_xyz(lighting.sun)*sun;
    __builtin_memcpy(n,&rgb,12);''')


def packed_store():
    return '''static inline void packed_xyz(void *dst,Axes position,Axes normal){
    // Keep the fourth axes private. The 8 + 16 byte stores never touch
    // alpha, texture coordinates or the next cache entry.
    Axes tail=__builtin_shufflevector(position,normal,2,4,5,6);
    __builtin_memcpy(dst,&position,8);
    __builtin_memcpy((unsigned char*)dst+8,&tail,16);
}
'''


def axes_test(ref,base):
    pose=between(ref,'static void vertex_pose(','#include "posed_vertices.h"')
    packed=sub(pose,'static void vertex_pose(', 'static __attribute__((noinline)) void packed_pose(')
    packed=sub(packed,'    pose_store(v,pos,normal);','    packed_xyz(v,pos,normal);')
    shared=(base/'posed_vertices.h').read_text()
    shared=shared[shared.index('static inline void pose_vertex('):]
    shared=sub(shared,'static inline void pose_vertex(', 'static inline void packed_shared(')
    shared=shared.replace('vertex_pose(', 'packed_pose(')
    # Compare the stores independently of the vector path for placement.
    # A lamp, baked color or a vertex behind the near plane still uses
    # the regular scalar equations. Actor-space reuse stays bit exact.
    body=direct_body(ref)
    before=between(body,'                transform(&v,place);','            }\n            const float *st=in->uv;')
    after='''                Axes pos=pose_axes(pose_xyz(v.pos),place)+pose_row(place+12);
                Axes n=pose_axes(pose_xyz(v.normal),place);
                if(!front){
                    float xyz[3]={pos[0],pos[1],pos[2]};
                    if(!(camera_depth(xyz)>=near_plane))return 0;
                }
                unsigned light;
                __builtin_memcpy(&light,in->light,4);
                if(point||light!=0xff000000u){
                    packed_xyz(&v,pos,n);
                    vertex_light(&v,in,d);
                    __builtin_memcpy(dst,&v,24);
                }else{
                    Axes dot=n*sun_dir;
                    float f=dot[0]+dot[1]+dot[2],direct=0;
                    if(f>0){
                        Axes square=n*n;
                        float len=shade_root(shade_floor(.000001f,square[0]+square[1]+square[2]));
                        direct=shade_floor(0,f*(1.f/len))*(65025.f*(1.f/65025.f));
                    }
                    packed_xyz(dst,pos,ambient+sun*direct);
                }
'''
    changes='''    Axes sun_dir=pose_xyz(lighting.light_dir);
    Axes ambient=pose_xyz(lighting.ambient),sun=pose_xyz(lighting.sun);
'''
    arms=[]
    for k in range(4):
        test=body
        if k&1:test=sub(test,'pose_vertex(', 'packed_shared(')
        if k&2:test=changes+sub(test,before,after)
        arms.append(test)
    return packed_store()+packed+shared+'\n',arms


def group_test(ref,base):
    decl,axes=axes_test(ref,base)
    src=axes[3]
    group='''
// Compute four independently normalized intensities using only SSE1.
// Transpose [z nx ny nz] so each component is in one register.
static inline Axes quad_sqrt(Axes v){
    Axes r;
    __asm__("sqrtps %1,%0":"=x"(r):"x"(v));
    return r;
}
static inline Axes quad_floor(Axes v,float limit){
    Axes r={limit,limit,limit,limit};
    __asm__("maxps %1,%0":"+x"(v):"x"(r));
    return v;
}
static inline void quad_light(LitVertex *v,Axes dir,Axes ambient,Axes sun){
    Axes a,b,c,d;
    __builtin_memcpy(&a,(unsigned char*)(v+0)+8,16);
    __builtin_memcpy(&b,(unsigned char*)(v+1)+8,16);
    __builtin_memcpy(&c,(unsigned char*)(v+2)+8,16);
    __builtin_memcpy(&d,(unsigned char*)(v+3)+8,16);
    Axes e=__builtin_shufflevector(a,b,0,4,1,5), f=__builtin_shufflevector(c,d,0,4,1,5);
    Axes g=__builtin_shufflevector(a,b,2,6,3,7), h=__builtin_shufflevector(c,d,2,6,3,7);
    Axes x=__builtin_shufflevector(e,f,2,3,6,7);
    Axes y=__builtin_shufflevector(g,h,0,1,4,5);
    Axes z=__builtin_shufflevector(g,h,2,3,6,7);
    Axes dot=x*dir[0]+y*dir[1]+z*dir[2];
    Axes len=quad_sqrt(quad_floor(x*x+y*y+z*z,.000001f));
    Axes k=quad_floor(dot*(1.f/len),0)*(65025.f*(1.f/65025.f));
    #pragma GCC unroll 4
    for(int j=0;j<4;j++){
        Axes rgb=ambient+sun*k[j];
        __builtin_memcpy(v[j].light,&rgb,12);
    }
}
'''
    fallback='return test_span_1(d,m,shared,place,runs,span,identity,front,point,uv,du,dv);'
    block=between(src,'                unsigned light;','            }\n            const float *st=in->uv;')
    quick='''                unsigned light;
                __builtin_memcpy(&light,in->light,4);
                if(light!=0xff000000u)'''+fallback+'''
                packed_xyz(dst,pos,n);
'''
    fast='    if(point)'+fallback+'\n'+sub(src,block,quick)
    fast+='''
    LitVertex *current=vertex_work.packed;
    unsigned j=0;
    for(;j+4<=count;j+=4)quad_light(current+j,sun_dir,ambient,sun);
    for(;j<count;j++){
        Vertex v;
        __builtin_memcpy(v.normal,current[j].light,12);
        PackedVertex neutral={.light={0,0,0,255}};
        light_span(&v,&neutral,d,0);
        __builtin_memcpy(current[j].light,v.normal,12);
    }
'''
    # Last arm retains scalar square roots but works from matrix rows
    # loaded once for the whole span. The camera and lamps are unchanged.
    compact=src.replace('    unsigned count=0;', '''    Axes r0=pose_row(place),r1=pose_row(place+4),r2=pose_row(place+8),r3=pose_row(place+12);
    unsigned count=0;''')
    compact=sub(compact,'pose_axes(pose_xyz(v.pos),place)+pose_row(place+12)','v.pos[0]*r0+v.pos[1]*r1+v.pos[2]*r2+r3')
    compact=sub(compact,'pose_axes(pose_xyz(v.normal),place)','v.normal[0]*r0+v.normal[1]*r1+v.normal[2]*r2')
    return decl+group,[axes[0],src,fast,compact]


def prepare(work,folder,mode):
    base=checked_06d()
    v=work/'video.c'
    src=v.read_text()
    reference=(base/'video.c').read_text()
    if direct_body(src)!=direct_body(reference):
        raise ValueError('Unexpected actor vertex control')
    if mode=='span':
        # Arm bit 0 inlines the model pose calculation including sharing.
        # Arm bit 1 computes all three sunlight channels with SSE1.
        pose=between(reference,'static void vertex_pose(','#include "posed_vertices.h"')
        pose=sub(pose,'static void vertex_pose(', 'static inline __attribute__((always_inline)) void span_pose(')
        shared=(base/'posed_vertices.h').read_text()
        shared=shared[shared.index('static inline void pose_vertex('):]
        shared=sub(shared,'static inline void pose_vertex(',
                   'static inline __attribute__((always_inline)) void span_shared(')
        shared=shared.replace('vertex_pose(', 'span_pose(')
        body=direct_body(reference)
        arms=[]
        for k in range(4):
            test=body
            if k&1:test=sub(test,'pose_vertex(', 'span_shared(')
            if k&2:test=sub(test,'light_span(', 'packed_light_span(')
            arms.append(test)
        src=install(src,pose+shared+'\n'+packed_light(reference),arms)
    elif mode=='axes':
        src=install(src,*axes_test(reference,base))
    elif mode=='quad':
        src=install(src,*group_test(reference,base))
    else:raise ValueError(mode)
    v.write_text(src)
