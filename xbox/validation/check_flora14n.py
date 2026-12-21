"""Compare ground-cover culling, geometry ring and submitted draws with 14m."""
from pathlib import Path
import os
import subprocess
import tempfile

Q = Path(__file__).resolve().parent
BASE = Q / 'runs/boot-focus/fix14m/records/reviewed'
SRC = Q.parent / 'src'
DATA = Q.parent / 'dist/playtests/Build-14m/EQOA/data'
CC = Path('C:/msys64/mingw64/bin/g++.exe')

def engine(path, namespace):
    source = (path / "media.cpp").read_text()
    grid = (path / "flora.hpp").read_text()
    def cut(a,b):
        return source[source.index(a):source.index(b,source.index(a))]
    matrix = 'void matrix(float *m)const{'
    assert grid.count(matrix) == 1
    grid = grid[grid.index('namespace flora {'):].replace(matrix, matrix+'++matrices;')
    cache = cut('struct Entry {', 'ActorInfo models[')
    lookup = cut('static const Mesh *lookup(', '// A failed combined read')
    render = cut('extern "C" void media_flora(', 'extern "C" int media_text(')
    render = render.replace('media_mesh(', namespace+'::media_mesh(')
    return ('namespace '+namespace+' {\nunsigned matrices,lookups;\n'+grid+'\n'+cache+
            '\n#include "record.inc"\n'+
            lookup.replace('extern "C" ', '').replace('return lookup(', '++lookups;return lookup(')+
            render.replace('extern "C" ', '').replace('draw_model(&d);','record(&d);')+'\n}\n')

RECORD = r"""
flora::Grid grass;
client::File ground,geometry[MEDIA_FILES];
bool planted=true,title_in_cache;
mesh_stream::Window window;
unsigned top,size;
alignas(16) unsigned char bytes[4*1024*1024];
std::vector<unsigned char> frame;
unsigned draws;
void record(const Draw *d){
    assert(d->kind==MEDIA_FLORA && d->mesh && d->mount);
    auto append=[](const void *p,unsigned n){
        auto a=static_cast<const unsigned char*>(p);
        frame.insert(frame.end(),a,a+n);
    };
    const Mesh *m=d->mesh;
    unsigned n=16+m->vertices*mesh_stride(m)+m->indices*2+m->passes*72;
    append(&n,4);append(m,n);append(d->mount,64);append(&d->tint,4);
    draws++;
}
void begin(unsigned world,unsigned budget,bool failures){
    size=budget;top=0;turn=1;
    memset(cache,0,sizeof cache);memset(next_mesh,0,sizeof next_mesh);
    char path[20];sprintf(path,"g%u.flr",world);ground.open(path);
    sprintf(path,"g%u.geo",world);geometry[MEDIA_FLORA].open(path,failures);
    assert(grass.load(ground));
}
"""

with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    (root/'record.inc').write_text(RECORD)
    (root/'compare.inc').write_text(engine(BASE,'prior')+engine(SRC,'now'))
    exe=root/'compare.exe'
    env=dict(os.environ,PATH=str(CC.parent)+os.pathsep+os.environ['PATH'])
    subprocess.run([CC,'-std=gnu++17','-O2','-fno-fast-math','-ffp-contract=off',
                    '-I',root,'-I',SRC,'-I',Q.parents[1]/'reverse_engineering/native_prototype/zone_walk_link',
                    Q/'check_flora14n.cpp','-o',exe],env=env,check=True)
    subprocess.run([exe,Q/'runs/flora14b'],cwd=DATA,env=env,check=True)
