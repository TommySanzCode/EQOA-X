"""Replay real same-slot placements and Halas fog through the CPU effect code."""
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

from emitters14l import DATA, PLACE, ZONE, SPECIAL_SIZE

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / 'src'
BASE = HERE / 'runs/boot-focus/fix14l/records/reviewed'


def make_cases(path):
    index = (DATA / 'w0.idx').read_bytes()
    events = (DATA / 'w0.evt').read_bytes()
    tree_size, = struct.unpack_from('<I', index, 12)
    with path.open('wb') as out:
        for zone, ids in [(152, [815, 982]), (116, [1109, 1153]), (13, [1537]), (16, [1334])]:
            info = ZONE.unpack_from(index, 32 + tree_size + zone * ZONE.size)
            offset, size, _, _, _, count = info[6:]
            out.write(struct.pack('<2I', zone, len(ids)))
            for i in ids:
                at = offset + size - (count - i) * PLACE.size
                p = PLACE.unpack_from(index, at)
                out.write(struct.pack('<I', i) + PLACE.pack(*p))
                off = p[0] * SPECIAL_SIZE
                out.write(events[off:off + SPECIAL_SIZE])


DISK = r'''
#include <cstdio>
namespace client {
struct File {
    FILE *f{};
    void open(const char *name) {
        if (f) fclose(f);
        f = fopen(name + 5, "rb");
    }
    bool read(unsigned at, void *dst, unsigned n) {
        return f && !fseek(f,at,SEEK_SET) && fread(dst,1,n,f)==n;
    }
};
}
'''

CHECKS = {
    'effects': r'''
unsigned active_emitters() {
    unsigned n=0;
    bool seen[capacity]{};
    for (auto &e:emitters) if (e.used) {
        if (e.time==tick) ++n;
        for (int i=e.first;i>=0;i=pool[i].next) {
            assert(i<capacity && !seen[i]);
            seen[i]=true;
        }
    }
    for (int i=head;i>=0;i=pool[i].next) {
        assert(i<capacity && !seen[i]);
        seen[i]=true;
    }
    for (bool b:seen) assert(b);
    return n;
}
''',
    'volumes': r'''
unsigned active_fields() {
    unsigned n=0,total=0;
    for (auto &f:fields) if (f.stamp==frame) {
        ++n;
        assert(f.first==total && f.first+f.count<=limit && f.count>0);
        for (unsigned i=0;i<f.count;++i) {
            int k=particles[frame&1][f.first+i].frame;
            assert(k>=0 && k<=(f.d->volume.type==3?7:60));
        }
        total+=f.count;
    }
    assert(total==used);
    return n;
}
void state(unsigned pass) {
    static Puff p[limit];
    static unsigned count;
    static uint64_t random;
    if (!pass) {
        count=used;random=seed;
        memcpy(p,particles[frame&1],used*sizeof(Puff));
    } else {
        assert(count==used && random==seed);
        assert(!memcmp(p,particles[frame&1],used*sizeof(Puff)));
    }
}
''',
}

MAIN = r'''
#include "effects.h"
#include "actors.h"
#include "sky.h"
#include "disk.hpp"
#include "projection.hpp"
#include <cmath>
#include <cassert>
#include <cstring>
#include <vector>
unsigned active_emitters();
unsigned active_fields();
void state(unsigned pass);
SceneWeather lighting{};
static RwlFrame view{};
static unsigned quads,fans;
static std::vector<EffectFan> frame;
const ActorInfo *media_actor(unsigned){return nullptr;}
void actors_flock(const Creature *,const float *){assert(false);}
int media_fetch(const char *name,unsigned at,void *dst,unsigned n) {
    client::File file;
    file.open(name);
    assert(file.read(at,dst,n));
    fclose(file.f);
    return 1;
}
void draw_quads(unsigned kind,const Surface *,const SpriteQuad *q,unsigned n,int) {
    assert(kind==MEDIA_WORLD && n>0 && n<=256);
    quads+=n;
    for (unsigned i=0;i<n;++i) {
        assert(q[i].width==q[i].height && std::isfinite(q[i].width));
        for (float x:q[i].pos) assert(std::isfinite(x));
        for (float x:q[i].rgba) assert(std::isfinite(x));
    }
}
void draw_fans(unsigned kind,const Surface *,const EffectFan *q,unsigned n) {
    assert(kind==MEDIA_WORLD && n>0 && n<=128);
    fans+=n;
    frame.insert(frame.end(),q,q+n);
    for (unsigned i=0;i<n;++i) {
        auto &p=q[i].p;
        for (float x:q[i].rgba) assert(std::isfinite(x));
        assert(q[i].rgba[3]>=-.0001f && q[i].rgba[3]<=1);
        // All four vertices must stay in a single camera-facing plane,
        // including when yaw changes between updates.
        for (auto &v:p) {
            float d=0;
            for (int j=0;j<3;++j) {
                assert(std::isfinite(v[j]));
                d+=(v[j]-p[0][j])*view.camera_direction[j];
            }
            assert(fabsf(d)<.01f);
        }
        for (int j=0;j<3;++j)
            assert(fabsf((p[0][j]-p[1][j])+(p[2][j]-p[3][j]))<.01f);
    }
}
void camera(unsigned t,bool enabled) {
    namespace pj=eqoa_room_walk_projection;
    pj::Matrix v,p,m;
    view.portrait=t>100;
    assert(pj::init_projection(p,55.f,view.portrait?.75287354f:1.4285715f,.1f,900));
    const float c=cosf(.05f*t),s=sinf(.05f*t),pitch=.67f*sinf(.08f*t);
    const float a=cosf(pitch),b=sinf(pitch);
    const float axes[3][3]={{c,0,-s},{-b*s,a,-b*c},{a*s,b,a*c}};
    for (int i=0;i<3;i++) {
        float offset=0;
        for (int j=0;j<3;j++) {
            v.setf(4*j+i,axes[i][j]);
            offset-=axes[i][j]*view.camera_origin[j];
        }
        view.camera_direction[i]=axes[2][i];
        v.setf(12+i,offset);
    }
    v.setf(15,1);
    pj::multiply(m,v,p);
    memcpy(view.view,v.words,64);
    memcpy(view.combined,m.words,64);
    memcpy(view.projection,p.words,64);
    if (!enabled) memset(view.projection,0,64);
}
// Independent oracle using projected final corners, no sphere or AABB.
// Every omitted card must be wholly outside one common side plane.
bool outside(const EffectFan &fan) {
    unsigned planes=15;
    for (const auto &v:fan.p) {
        float p[3]={};
        for (int j=0;j<3;j++)
            for (int k=0;k<3;k++)
                p[j]+=(v[k]-view.camera_origin[k])*view.view[4*k+j];
        float x=p[0]*view.projection[0], y=p[1]*view.projection[5];
        float w=p[2], h=w*(view.portrait?1.f:240.f/224.f);
        planes&=(x < -w)|((x>w)<<1)|((y < -h)<<2)|((y>h)<<3);
    }
    return planes!=0;
}
void compare(const std::vector<EffectFan> &original) {
    size_t index=0;
    for (const auto &f:original) {
        if (index<frame.size() && !memcmp(&frame[index],&f,sizeof f)) ++index;
        else assert(outside(f));
    }
    assert(index==frame.size());
}
int main(int argc,char **argv) {
    static_assert(sizeof(Place)==72 && sizeof(Special)==256);
    assert(argc==2);
    FILE *data=fopen(argv[1],"rb");assert(data);
    lighting.seconds=1/30.f;
    lighting.hour=1;
    lighting.ambient[0]=.75f;lighting.sun[1]=.85f;lighting.light_dir[1]=.4f;
    unsigned submitted[2][2]{};
    for (unsigned test=0;test<4;++test) {
        unsigned zone,count,id[2];Place p[2];Special def[2];
        auto read=[&](auto &dst){assert(fread(&dst,sizeof dst,1,data)==1);};
        read(zone);read(count);assert(count==1 || count==2);
        for (unsigned i=0;i<count;++i) {
            read(id[i]);read(p[i]);read(def[i]);
            assert(def[i].id==p[i].id);
            if (test) assert(p[i].kind==0xc300 && def[i].volume.type==(test==3?4:3));
            else assert(p[i].kind==0xc100);
            if (i) assert(p[0].room!=p[i].room && p[0].slot==p[i].slot && p[0].id==p[i].id);
        }
        std::vector<EffectFan> original[150];
        unsigned total=0;
        for (int j=0;j<3;++j) view.camera_origin[j]=(p[0].pos[j]+p[count-1].pos[j])*.5f;
        for (unsigned pass=0;pass<=(test&&!LEGACY);++pass) {
            effects_open(0);volumes_reset();
            quads=fans=0;
            for (unsigned t=1;t<=150;++t) {
                frame.clear();
                camera(t,pass);
                effects_begin();volumes_begin();
                // Alternate order and temporarily hide the first room.
                bool hidden=count==2 && t>=61 && t<=90;
                for (unsigned k=0;k<count;++k) {
                    unsigned i=(k+t)%count;
                    if (hidden && !i) continue;
                    auto add=test?volumes_add:effects_emit;
#if LEGACY
                    add(p+i,def+i,zone);
#else
                    add(p+i,def+i,zone,id[i]);
#endif
                }
                effects_draw();volumes_draw(&view,t*33);
                unsigned active=test?active_fields():active_emitters();
                assert(active==(LEGACY?1u:count-hidden));
                submitted[pass][view.portrait]+=frame.size();
                if (!pass) original[t-1]=frame;
                else compare(original[t-1]);
            }
            if (test) state(pass);
            assert(test?fans>0:quads>0);
            if (!pass) total=fans;
            else assert(fans<total);
            printf("%s zone %u: %u submitted, %u active together, %u sprites, %u / %u volume cards\n",
                LEGACY?"14l":pass?"culled":"current",zone,count,LEGACY?1u:count,quads,fans,total);
        }
    }
    if (!LEGACY) for (unsigned portrait=0;portrait<2;portrait++){
        assert(submitted[1][portrait]>0 && submitted[1][portrait]<submitted[0][portrait]);
        printf("%s: %u / %u volume cards, retained bytes and order match\n",
            portrait?"portrait":"field",submitted[1][portrait],submitted[0][portrait]);
    }
    fclose(data);
}
'''


def main():
    compiler = Path(shutil.which('g++') or 'C:/msys64/mingw64/bin/g++.exe')
    env = dict(os.environ, PATH=str(compiler.parent) + os.pathsep + os.environ['PATH'])
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / 'disk.hpp').write_text(DISK)
        (work / 'main.cpp').write_text(MAIN)
        cases = work / 'cases.bin'
        make_cases(cases)
        for source in (BASE, SRC):
            if source == BASE and not (source / 'effects.cpp').exists():
                continue
            shutil.copyfile(source / 'effects.h', work / 'effects.h')
            for name, check in CHECKS.items():
                cpp = name + '.cpp'
                (work / cpp).write_text((source / cpp).read_text() + '\n#include <cassert>\n' + check)
            exe = work / 'replay.exe'
            subprocess.run([compiler, '-std=gnu++17', '-O2', '-ffp-contract=off',
                            f'-DLEGACY={int(source == BASE)}', '-I', SRC, '-I',
                            SRC.parents[1] / 'reverse_engineering/native_prototype/zone_walk_link',
                            'effects.cpp', 'volumes.cpp', 'main.cpp', '-o', exe],
                           cwd=work, env=env, check=True)
            subprocess.run([exe, cases], cwd=DATA, env=env, check=True)


if __name__ == '__main__':
    main()
