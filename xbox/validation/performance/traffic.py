"""Instrument the real scenery code. No game connection, Xbox timings or driver calls."""
from probe import *
from selector import tests
import statistics
def companion(target):
    src=(target/'video.c').read_text()
    sections=[('typedef struct Vertex ','#define MASK'),
              ('static float camera_depth(', 'typedef struct {unsigned char *base; unsigned used'),
              ('typedef float Axes ','// Defer skinning')]
    (target/'renderer.inc').write_text('\n'.join(src[src.index(a):src.index(b,src.index(a))] for a,b in sections))
    subprocess.run([cc/'gcc.exe','-std=gnu11','-O2','-fno-fast-math','-ffp-contract=off','-I',target,
                    '-I',P/'include','-c',A/'traffic.c','-o',target/'traffic.o'],env=env,check=True)
    return ['traffic.o']
def run(tag,src,caps=(0,160),full=False,count=8):
    exe=build('gpu-input-'+tag,src,'traffic.cpp')
    for cap in caps:
        workload=tests() if full else sample()
        rows=execute(exe,f'draw-{tag}-{cap}',[r[:7]+[cap,count] for r in workload])
        print(tag,cap,flush=True)
        for name,subset in [('bridge',rows[:176]),('town',rows[176:208]),('global',rows[208:])]:
            if subset:print(name,len(subset),*[round(statistics.mean(float(r[k]) for r in subset),1) for k in
                         ('us','raw','built','bulk','individual','tris','materials','batches','wraps','other')],flush=True)
if __name__=='__main__':
    run('prior',BASE,full=True)
    run('current',X/'src',full=True)
