from pathlib import Path
import hashlib,json,os,random,struct,subprocess
HERE=Path(__file__).resolve().parent
OUT=HERE/'eula_host';OUT.mkdir(exist_ok=True)
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
sources=[HERE.parent/'native/eula.cpp',HERE/'eula_test.cpp'];exe=OUT/'eula_test.exe'
command=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror',*map(str,sources),'-o',str(exe)]
r=subprocess.run(command,env=env,capture_output=True,text=True);(OUT/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
r=subprocess.run([str(exe)],env=env,capture_output=True,text=True,check=True);report=json.loads(r.stdout)
rng=random.Random(0x40c368)
commands=['F','R']
keys=[0x13,0x8a,0x14,0x8b,0x11,0x88,0x12,0x89,0x0d,0x86,0x84,0x1b,0x90,0x85,0x91]
for i in range(10000):
    op=rng.choices(['F','R','U','D'],weights=[1,12,2,5])[0]
    commands.append(op if op!='D' else f'D {rng.choice(keys)} {rng.randrange(4)}')
commands+=['F','R']+['D 139 0']*450+['R','U']+['D 138 0']*450
batch='\n'.join(commands)+'\n';(OUT/'actions.txt').write_text(batch)
r=subprocess.run([str(exe),'trace'],input=batch,env=env,capture_output=True,text=True,check=True);(OUT/'trace.csv').write_text(r.stdout)
actual=r.stdout.splitlines();assert len(actual)==len(commands)
selection=scroll=lines=repeat=direction=0;reflow=True;notice=active=visible=False
event_counts={};reference=[]
def move(up,events):
    global scroll
    if (scroll>0 if up else scroll<lines-17):scroll+=-1 if up else 1;events.append('S11')
    else:events.append('S9')
def fbits(x):return struct.unpack('<I',struct.pack('<f',x))[0]
for command,observed in zip(commands,actual):
    parts=command.split();op=parts[0];events=[]
    if op=='F':active=True;visible=True;selection=0;notice=False;events=['W']
    elif op=='U':
        if active:repeat=0
    elif visible and op=='R':
        if notice:events.append('T')
        if reflow:lines=416;reflow=False;scroll=0
        if repeat:
            repeat-=1
            if not repeat:repeat=2;move(direction<1,events)
        events.append(f'D{scroll}:{fbits(scroll/(lines-17))}:{34 if selection==0 else 50}:{234 if selection==1 else 250}:{int(notice)}')
    elif active and op=='D':
        key,flags=map(int,parts[1:]);repeat=0
        if key in [0x13,0x8a,0x14,0x8b] and not notice:
            direction=-1 if key in [0x13,0x8a] else 1;repeat=10;move(direction<1,events)
        elif key in [0x11,0x88,0x12,0x89] and not notice:
            wanted=0 if key in [0x11,0x88] else 1
            if wanted!=selection:selection=wanted;events=['S11','T']
        elif key in [0x0d,0x86]:
            if notice:notice=False;events=['S8']
            elif selection:events=['S15','F'];active=False
            else:notice=True;events=[f'N{0x70b if flags&2 else 0x70a}','S15']
    predicted=','.join(map(str,[selection,scroll,lines,repeat,direction,int(reflow),int(notice),int(active),416]))+','+';'.join(events)
    assert predicted==observed,(command,predicted,observed)
    for e in events:event_counts[e[0]]=event_counts.get(e[0],0)+1
    reference.append(predicted)
(OUT/'reference.csv').write_text('\n'.join(reference)+'\n')
report.update(independent_trace_steps=len(commands),events=event_counts,target_execution=False,original_execution=False,
    inputs={str(p.relative_to(HERE.parent)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources+[HERE.parent/'native/eula.hpp',Path(__file__)]})
(OUT/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
