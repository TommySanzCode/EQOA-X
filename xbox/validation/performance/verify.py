"""Re-run the PC comparison against an extracted reference client source and converted game.
The default run covers the timer, screen tests, the route and the full workload sweep.
Add --depth for the independent software depth and projected-face checks.
"""
import argparse
from probe import *
import sweep,depth_check,world_depth

def program(src,exe):
    subprocess.run([cc/'g++.exe','-std=c++17','-O2','-ffp-contract=off',
                    '-I',X/'src','-I',X/'input','-I',N,'-I',P/'include',A/src,'-o',W/exe],env=env,check=True)
    return W/exe

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--depth',action='store_true')
    args=ap.parse_args()
    assert (BASE/'region.cpp').is_file() and (B/'data/w0.geo').is_file(),(BASE,B)
    W.mkdir(exist_ok=True,parents=True)
    subprocess.run([program('range.cpp','range.exe')],check=True,env=env)
    subprocess.run([program('cover.cpp','cover.exe')],check=True,env=env)
    subprocess.run([sys.executable,'-B',V/'check_fps14n.py'],env=env,check=True)
    subprocess.run([sys.executable,'-B',V/'check_scenery.py',B/'data'],env=env,check=True)
    old=build('old',BASE)
    new=build('current',X/'src')
    execute(old,'first',sample(),'c1a0')
    for cap in [0,160,96,72]:
        execute(new,f'current-{cap}-first',[r[:7]+[cap,3] for r in sample()],'c1a0')
    sweep.main('current',old,new)
    if args.depth:
        depth_check.compile_oracle()
        old=depth_check.prepare('baseline')
        new=depth_check.prepare('active')
        limited=(0,160,96,72)
        fail=False
        for cap in limited:
            pts=[r[:7]+[cap,2] for r in depth_check.routes()]
            fail|=bool(depth_check.compare(f'current-{cap}',pts,old,new))
        fail|=world_depth.run('current',old,new,limited)
        check=program('clip_metrics.cpp','clip_metrics.exe')
        with (W/'clip-metrics.txt').open('w') as dest:
            for group,w in [('current',0),*((f'current-world{w}',w) for w in world_depth.WORLDS)]:
                for cap in limited:
                    print(group,cap,file=dest,flush=True)
                    subprocess.run([check,W/f'{group}-{cap}-current.bin',B/f'data/w{w}.geo',str(cap)],
                                   env=env,stdout=dest,check=True)
        if fail:raise RuntimeError('Check the depth logs for changes.')
    print('Results in',W)
if __name__=='__main__':main()
