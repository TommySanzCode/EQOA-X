"""Check the field shader's detail and ordinary alpha paths without a GPU.

Compile the real setup and material writes against nxdk's register definitions,
then evaluate field.vp on those constants. This tests ideal blend arithmetic,
not the console's colour rounding or driver behaviour.
"""
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

XBOX = Path(__file__).resolve().parents[1]
SRC = XBOX / 'src'
sys.path.insert(0, str(XBOX))
from build import SDK, ZONE, shader


STUBS = r'''
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <nv_objects.h>
#include <nv_regs.h>
#include "media.h"
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "%d: %s\n", __LINE__, #x); exit(1); } } while (0)
#define ffs __builtin_ffs
#define PROFILE_ADD(key,n) ((void)0)
#define texture_address(kind,s) NULL
#define texture_filter(kind,s,n) 0
#define wardrobe_palette(trim,paint) NULL
#define actor_fabric(id) NULL
#define bind_stream(stride) ((void)0)
#define field_flush() ((void)0)
static unsigned inks, drawing_mesh, white[16];
static float m_model[16], m_view[16], m_proj[16], constants[16];
static struct { float near_z, far_z, fog[3]; } lighting = {8, 40, {.25f,.5f,.75f}};
static uint32_t buffer[256], reg[0x2000];
static uint32_t *pb_begin(void) { return buffer; }
static void pb_push(uint32_t *p,unsigned cmd,unsigned n){ *p = cmd | (n<<18); }
static uint32_t *pb_push1(uint32_t *p,unsigned cmd,unsigned x){
    pb_push(p,cmd,1); p[1]=x; return p+2;
}
static uint32_t *pb_push2(uint32_t *p,unsigned cmd,unsigned a,unsigned b){
    pb_push(p,cmd,2); p[1]=a; p[2]=b; return p+3;
}
static uint32_t *pb_push4(uint32_t *p,unsigned cmd,unsigned a,unsigned b,unsigned c,unsigned d){
    pb_push(p,cmd,4); p[1]=a; p[2]=b; p[3]=c; p[4]=d; return p+5;
}
static void pb_end(uint32_t *end) {
    CHECK(end <= buffer+128);
    for (const uint32_t *p=buffer; p<end;) {
        unsigned cmd=*p & 0x1fff, n=*p++>>18;
        CHECK(n && p+n<=end && cmd+4*n<=0x2000);
        if (cmd==NV20_TCL_PRIMITIVE_3D_VP_UPLOAD_CONST_X) {
            CHECK(n==16);
            if (reg[NV20_TCL_PRIMITIVE_3D_VP_UPLOAD_CONST_ID]==96+14)
                memcpy(constants,p,sizeof constants);
        } else for(unsigned j=0;j<n;++j) reg[cmd+j*4]=p[j];
        p+=n;
    }
}
#define field_begin(n) pb_begin()
#define field_end pb_end
static void setup(void) {
    uint32_t *p;
    #include "gpu_setup.inc"
}
'''

PROBE = r'''
#define READ(x) reg[NV097_SET_##x]
#define FIELD(x,mask) (((x)&(mask))>>__builtin_ctz(mask))
#define INPUT(k,src,map) do { \
    CHECK(FIELD(icw,NV097_SET_COMBINER_ALPHA_ICW_##k##_SOURCE)==src); \
    CHECK(FIELD(icw,NV097_SET_COMBINER_ALPHA_ICW_##k##_MAP)==map); \
    CHECK(icw & NV097_SET_COMBINER_ALPHA_ICW_##k##_ALPHA); \
} while (0)
static void row(int kind,int mesh,int blend,int alpha,const float *values) {
    printf("%d %d %d %d",kind,mesh,blend,alpha);
    for(int j=0;j<16;j++) printf(" %.9g",values[j]);
    puts("");
}
int main(void) {
    setup();
    CHECK(READ(SPECULAR_ENABLE)==1);
    CHECK(FIELD(READ(COMBINER_CONTROL),NV097_SET_COMBINER_CONTROL_ITERATION_COUNT)==1);
    unsigned icw=READ(COMBINER_ALPHA_ICW);
    INPUT(A,8,0); INPUT(B,4,0); INPUT(C,5,0); INPUT(D,0,1);
    // Only the unshifted A*B + C*D sum writes to spare0.a.
    CHECK(READ(COMBINER_ALPHA_OCW)==MASK(NV097_SET_COMBINER_ALPHA_OCW_SUM_DST,12u));
    CHECK(READ(COMBINER_SPECULAR_FOG_CW1)==
        (MASK(NV097_SET_COMBINER_SPECULAR_FOG_CW1_G_SOURCE,12u) |
         NV097_SET_COMBINER_SPECULAR_FOG_CW1_G_ALPHA));
    CHECK(READ(COMBINER_SPECULAR_FOG_CW0)==
        (MASK(NV097_SET_COMBINER_SPECULAR_FOG_CW0_A_SOURCE,8u) |
         MASK(NV097_SET_COMBINER_SPECULAR_FOG_CW0_B_SOURCE,4u) |
         MASK(NV097_SET_COMBINER_SPECULAR_FOG_CW0_D_SOURCE,5u)));
    printf("%08x %08x\n", icw, READ(COMBINER_ALPHA_OCW));
    Surface s={.rgba={255,255,255,255}};
    Place place={.color={255,255,255,255}};
    unsigned alpha[]={0,117,255};
    for(unsigned i=0;i<3;i++) for(unsigned b=0;b<=4;b++)
        for(unsigned kind=0;kind<MEDIA_FILES;kind++) for(unsigned mesh=0;mesh<=1;mesh++) {
            drawing_mesh=mesh; s.blend=b; s.rgba[3]=alpha[i];
            material(kind,&s,&place,0xffffffff,NULL);
            if (b==4) {
                CHECK(READ(BLEND_ENABLE) && !READ(DEPTH_MASK));
                CHECK(READ(BLEND_FUNC_SFACTOR)==NV097_SET_BLEND_FUNC_SFACTOR_V_ZERO);
                CHECK(READ(BLEND_FUNC_DFACTOR)==NV097_SET_BLEND_FUNC_DFACTOR_V_SRC_ALPHA);
                CHECK(READ(BLEND_EQUATION)==NV097_SET_BLEND_EQUATION_V_FUNC_ADD);
            }
            row(kind,mesh,b,alpha[i],constants);
        }
    row(-1,0,0,255,tint);
}
'''


def capture():
    video = (SRC / 'video.c').read_text()
    overlay = (SRC / 'overlay.inc').read_text()
    def function(signature):
        return video[video.index(signature):].split('\n}', 1)[0] + '\n}'
    bound = video[:video.index('} bound;')].rsplit('static struct {', 1)[1]
    code = '\n'.join([
        next(s for s in video.splitlines() if s.startswith('#define MASK(')),
        STUBS, 'static struct {' + bound + '} bound;',
        function('static inline float shade_floor('), function('static void material('),
        next(s for s in overlay.splitlines() if 'static const float tint[16]' in s),
        PROBE,
    ])
    cc = Path(os.environ.get('CC', 'C:/msys64/mingw64/bin/gcc.exe'))
    with tempfile.TemporaryDirectory(prefix='detail-fog-') as temp:
        work = Path(temp)
        shutil.copyfile(ZONE / 'base.inl', work / 'base.inl')
        shader(work)
        (work / 'check.c').write_text(code)
        env = dict(os.environ, PATH=str(cc.parent)+os.pathsep+os.environ['PATH'],
                   TEMP=temp, TMP=temp, TMPDIR=temp)
        subprocess.run([cc, '-std=c11', '-O2', '-I', work, '-I', SRC, '-I', SDK/'lib/pbkit',
                        'check.c', '-o', 'check.exe'], env=env, cwd=work, check=True, timeout=60)
        return subprocess.check_output([work/'check.exe'], env=env, cwd=work,
                                       text=True, timeout=15).splitlines()


def colour(program, constants, depth, vertex):
    """Interpret the colour instructions from the point where R0 holds view space."""
    regs = {'R0': (0, 0, depth, 1), 'v[2]': vertex}
    for i in range(4):
        regs[f'c[{14+i}]'] = constants[4*i:4*i+4]
    def value(source, lane):
        name, _, swizzle = source.lstrip('-').partition('.')
        index = 'xyzw'.index(swizzle[lane % len(swizzle)]) if swizzle else lane
        return regs[name][index] * (-1 if source.startswith('-') else 1)
    for op, dest, *args in program:
        name, _, mask = dest.partition('.')
        result = list(regs.get(name, [math.nan]*4))
        for lane in map('xyzw'.index, mask or 'xyzw'):
            v = [value(arg, lane) for arg in args]
            if op == 'MOV': out = v[0]
            elif op == 'ADD': out = v[0]+v[1]
            elif op == 'MUL': out = v[0]*v[1]
            elif op == 'MAD': out = v[0]*v[1]+v[2]
            elif op == 'MIN': out = min(v)
            elif op == 'MAX': out = max(v)
            else: raise ValueError(op)
            result[lane] = out
        regs[name] = result
    return regs['o[COL0]'], regs['o[COL1]']


def run():
    words, *rows = capture()
    vp = (SRC / 'field.vp').read_text()
    program = [s.split('#')[0].replace(',', ' ').strip().rstrip(';').split()
               for s in vp.splitlines()]
    program = [s for s in program if s]
    start = next(i for i,s in enumerate(program) if s[:2] == ['MAD', 'R1'])
    stop = next(i for i,s in enumerate(program) if s[:2] == ['MOV', 'o[TEX0]'])
    detail = other = 0
    for row in rows:
        kind, mesh, blend, alpha, *values = row.split()
        layer = (kind, mesh, blend) == ('0', '1', '4')
        constants = list(map(float, values))
        for z in (0, 8, 16, 24, 32, 40, 56):
            vis = 1 if kind in ('3', '-1') else min(1, max(0, (40-z)/32))
            fog = (.25,.5,.75) if kind not in ('3','-1') and blend in ('0','3') else (0,0,0)
            for a in (0, .375, 1):
                vertex = (.75,.5,.25,a)
                primary, secondary = colour(program[start:stop], constants, z, vertex)
                for tex in (0,.25,.65,1):
                    actual = [tex*x+y for x,y in zip(primary,secondary)]
                    expected = [tex*x*vis+y*(1-vis) for x,y in zip(vertex,fog)]
                    base = tex*a*int(alpha)/255
                    expected.append(base*vis+(1-vis) if layer else base)
                    if any(not math.isclose(x,y,abs_tol=1e-6) for x,y in zip(actual,expected)):
                        raise ValueError((row,z,a,tex,actual,expected))
                    if layer: detail += 1
                    else: other += 1
    print(f'PASS: RC0 {words}, {detail} detail + {other} ordinary/HUD = {detail+other} cases')


if __name__ == '__main__':
    run()
