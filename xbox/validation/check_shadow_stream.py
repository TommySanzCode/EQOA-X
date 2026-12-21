"""Compare Xbox shadow packets with the 07d indexed triangles on the desktop.

Use the real near-plane clipper, command allocator and nxdk method numbers.
The fake pbkit records commands only. This does not emulate GPU execution.
"""
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / 'src'
REVIEWED = HERE / 'runs/boot-focus/fix07d/records/reviewed'
PBKIT = HERE.parents[1] / 'reverse_engineering/vendor/nxdk/lib/pbkit'

STUB = r'''
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <nv_objects.h>
#include <nv_regs.h>
#include "media.h"
#define CHECK(test) do { if (!(test)) { \
    fprintf(stderr, "line %d: %s\n", __LINE__, #test); exit(1); } } while (0)

// One real field allocator may pack multiple submissions into a pbkit block.
static uint32_t block[256];
static unsigned max_block, resets;
static uint32_t *pb_begin(void) { return block; }
static void pb_end(uint32_t *p) {
    unsigned words = p - block;
    CHECK(words && words <= 128);
    if (words > max_block) max_block = words;
}
static void pb_reset(void) { ++resets; }
static void pb_push(uint32_t *p, unsigned method, unsigned n) {
    *p = method | (n << 18);
}
static uint32_t *pb_push1(uint32_t *p, unsigned method, unsigned data) {
    pb_push(p, method, 1); p[1] = data;
    return p + 2;
}
#include "command_stream.h"
'''

TRACE = r'''
#include "near_clip.h"
_Static_assert(sizeof(Vertex) == 9 * sizeof(float), "inline vertex layout");
enum { LIMIT = 1025, CAP = 6 * LIMIT };
static float m_proj[16], biased[16], m_view[16], near_plane = .5f;
static struct { int valid; } bound;
static unsigned scene_stats[16], phase, legacy, streamed;
static unsigned vertices, compared, batches, breaks, max_packet;
static Vertex reference[CAP], gpu[1024];
static unsigned gpu_next, vertex_limit = 1024, frame_index_words[768];

static const Surface *texture_address(unsigned kind, const Surface *s) {
    CHECK(kind == MEDIA_SKY && s && s->bytes && phase == 0);
    phase = 1;
    return streamed ? s : NULL;
}
static void vertex_stride(unsigned stride) {
    CHECK(phase == 1 && stride == 36);
    phase = 2;
}
static void sprite_material(unsigned kind, const Surface *s) {
    CHECK(phase == 2 && kind == MEDIA_SKY && s->bytes);
    phase = 3;
}
static unsigned emit(const Vertex *v) {
    CHECK(legacy && phase == 4 && gpu_next < vertex_limit);
    gpu[gpu_next] = *v;
    return gpu_next++;
}
static void wait_and_wrap(void) { CHECK(legacy); gpu_next = 0; }
static void submit(unsigned n) {
    CHECK(legacy && phase == 4 && n <= 768 && n % 3 == 0 && vertices+n <= CAP);
    for (unsigned i = 0; i < n; ++i) {
        CHECK(frame_index_words[i] < gpu_next);
        reference[vertices++] = gpu[frame_index_words[i]];
    }
}

static unsigned reservation;
static uint32_t *reserve(unsigned words) {
    CHECK(words && words <= 128);
    reservation = words;
    return field_begin(words);
}
static void inspect(uint32_t *end) {
    const uint32_t *p = command_next;
    unsigned words = end - p;
    CHECK(words <= reservation && end <= block + 128);
    if (words > max_packet) max_packet = words;
    if (words == (legacy ? 21u : 23u)) {
        CHECK(!bound.valid && (phase == 3 || phase == 4));
        if (!legacy) {
            CHECK(p[0] == (NV097_BREAK_VERTEX_BUFFER_CACHE | 1u<<18) && p[1] == 0);
            p += 2;
            ++breaks;
        }
        CHECK(p[0] == (NV097_SET_DEPTH_TEST_ENABLE | 1u<<18) && p[1] == 1);
        CHECK(p[2] == (NV20_TCL_PRIMITIVE_3D_VP_UPLOAD_CONST_ID | 1u<<18) && p[3] == 104);
        CHECK(p[4] == (NV20_TCL_PRIMITIVE_3D_VP_UPLOAD_CONST_X | 16u<<18));
        CHECK(!memcmp(p+5, phase == 3 ? biased : m_proj, sizeof m_proj));
        ++phase;
    } else {
        CHECK(!legacy && phase == 4 && words >= 32 && words <= 113);
        unsigned payload = words - 5, n = payload / 9;
        CHECK(payload % 27 == 0 && compared + n <= vertices);
        CHECK(p[0] == (NV097_SET_BEGIN_END | 1u<<18) && p[1] == TRIANGLES);
        CHECK(p[2] == (0x40000000u | NV097_INLINE_ARRAY | payload<<18));
        CHECK(end[-2] == p[0] && end[-1] == NV097_SET_BEGIN_END_OP_END);
        CHECK(!memcmp(p+3, reference+compared, n*sizeof(Vertex)));
        compared += n;
        ++batches;
    }
    field_end(end);
}
#define field_begin reserve
#define field_end inspect
'''

CASES = r'''
static ShadowTriangle tris[LIMIT];
static unsigned total_vertices, total_batches, total_cases;
static void compare(const Surface *s, unsigned count, unsigned expected) {
    vertices = compared = batches = breaks = 0;
    for (int old = 1; old >= 0; --old) {
        legacy = old;
        bound.valid = 1;
        gpu_next = phase = 0;
        memset(scene_stats, 0, sizeof scene_stats);
        // Include a push-buffer reset during the long stream.
        command_limit = count > 400 ? 512 : 0;
        if (old) indexed_07d(s, tris, count);
        else draw_shadows(s, tris, count);
        field_flush();
        unsigned needs_texture = count && s && s->bytes;
        unsigned active = needs_texture && streamed;
        CHECK(phase == (active ? 5u : needs_texture));
        CHECK(bound.valid == !active && vertices == expected);
        if (!old) {
            CHECK(breaks == 2 * active && !gpu_next && compared == vertices);
            CHECK(batches == (expected+11)/12);
            CHECK(scene_stats[12] == batches && scene_stats[13] == expected/3);
        }
    }
    total_vertices += compared;
    total_batches += batches;
    ++total_cases;
}
int main(void) {
    Surface s = {.bytes=1024}, empty = {0};
    m_view[10] = 1;
    for (unsigned i=0; i<16; ++i) m_proj[i] = biased[i] = (i+1)*.125f;
    const float bias = 2490.f * (16777215.f / 8388592.f);
    for (unsigned i=2; i<16; i+=4) biased[i] -= bias*biased[i+1];
    streamed = 1;
    compare(NULL, 1, 0);
    compare(&empty, 1, 0);
    compare(&s, 0, 0);
    streamed = 0;
    compare(&s, 1, 0);
    streamed = 1;
    const unsigned per_mask[] = {0,3,3,6,3,6,6,3};
    const unsigned sizes[] = {1, 4, 5, 399, 400, 401, LIMIT};
    for (unsigned k=0; k<sizeof sizes/sizeof *sizes; ++k)
        for (unsigned start=0; start<8; ++start) {
            unsigned expected = 0;
            for (unsigned i=0; i<sizes[k]; ++i) {
                unsigned mask = (start+i)%8;
                expected += per_mask[mask];
                for (unsigned j=0; j<3; ++j) {
                    float z = mask & (1u<<j) ? (i%5 == 2 ? near_plane : 1.25f+j) : -.3f*j;
                    tris[i].v[j] = (ShadowVertex){{i*.5f+j, 3.f-j*j, z},
                                                  {.125f*j, .001f*i}, .65f-.125f*j};
                }
            }
            compare(&s, sizes[k], expected);
        }
    CHECK(resets && max_packet == 113);
    printf("PASS: %u cases, 8 near masks, up to %u input triangles, "
           "%u identical vertices, %u inline batches, max packet/block %u/%u words\n",
           total_cases, LIMIT, total_vertices, total_batches, max_packet, max_block);
    return 0;
}
'''


def shadow_source(text):
    return text[text.index('static void shadow_projection('):]


def run():
    video = (SRC / 'video.c').read_text()
    old = (REVIEWED / 'video.c').read_text()
    if (SRC / 'near_clip.h').read_text() != (REVIEWED / 'near_clip.h').read_text():
        raise ValueError('Recheck near_clip.h against 07d')
    media = (SRC / 'media.h').read_text()
    old_media = (REVIEWED / 'media.h').read_text()
    for name in ('Surface', 'ShadowVertex', 'ShadowTriangle'):
        end = media.index('} '+name+';') + len(name) + 3
        if media[media.rindex('typedef struct', 0, end):end] not in old_media:
            raise ValueError(f'Recheck shared {name} against 07d')
    vertex = next(line for line in video.splitlines() if line.startswith('typedef struct Vertex '))
    depth = video[video.index('static float camera_depth('):].split('\n}', 1)[0] + '\n}'
    if vertex not in old or depth not in old:
        raise ValueError('Recheck shared vertex layout or camera depth against 07d')
    harness = '\n'.join([
        STUB, vertex, TRACE, depth,
        '#define draw_shadows indexed_07d\n#define shadow_projection projection_07d',
        shadow_source(old), '#undef draw_shadows\n#undef shadow_projection',
        next(line for line in (SRC / 'paint.inc').read_text().splitlines() if line.endswith('} TextureInk;')),
        'static const Surface *shadow_texture(unsigned k,const Surface *s,TextureInk t){',
        '    CHECK(!t.first && !t.second && !t.cloth); return texture_address(k,s); }',
        '#define texture_address shadow_texture',
        shadow_source(video), CASES,
    ])
    cc = Path(os.environ.get('CC', 'C:/msys64/mingw64/bin/gcc.exe'))
    with tempfile.TemporaryDirectory(prefix='shadow-stream-') as temp:
        work = Path(temp)
        (work / 'pbkit').mkdir()
        (work / 'pbkit/pbkit.h').touch()
        (work / 'check.c').write_text(harness)
        env = dict(os.environ, PATH=str(cc.parent)+os.pathsep+os.environ['PATH'],
                   TMP=temp, TEMP=temp, TMPDIR=temp)
        subprocess.run([cc, '-std=c11', '-O2', '-ffp-contract=off', '-fno-fast-math',
                        '-I', work, '-I', SRC, '-I', PBKIT, 'check.c', '-o', 'check.exe'],
                       cwd=work, env=env, check=True, timeout=60)
        subprocess.run([work / 'check.exe'], cwd=work, env=env, check=True, timeout=15)


if __name__ == '__main__':
    run()
