import time,sys,json,subprocess
from pathlib import Path
q=Path('xbox/validation').resolve()
sys.path.insert(0,str(q))
from console_run import request
from verify_replay import diff
root=q/'runs/boot-focus'
tag='plant14_'+str(time.time_ns())
name='leaves14b'
dest=root/tag
assert not dest.exists()
p=subprocess.Popen([sys.executable,'-B',q/'console_run.py',root,tag,'boot','--iso',root/(name+'.iso'),'--startup-map',root/name/'client.map'])
live=False
try:
    for _ in range(330):
        if p.poll()!=None:raise RuntimeError('boot failed')
        if (dest/'status.json').exists():
            status=json.loads((dest/'status.json').read_text())
            if status['status']=='running':
                live=True;break
        time.sleep(.2)
    assert live
    folder=dest/status['capture']
    for i in range(4):
        if i:request(root,tag,[dict(buttons=['x'],hold=.32,gap=.28)],observe_route=True)
        for _ in range(200):
            if not (folder/'startup.jsonl').exists():time.sleep(.14);continue
            logs=(folder/'startup.jsonl').read_text().splitlines()[-14:]
            if sum(('"scene": '+str(i+20) in r or '"scene":'+str(i+20) in r) for r in logs)>=6:break
            time.sleep(.14)
        path=Path(request(root,tag,[dict(hold=.25,gap=.1)]))
        assert path.parent==folder and json.loads(path.with_suffix('.json').read_text())['inspection']==20+i
        print(i,path.name,flush=True)
        if i%2:print(diff(last,path),flush=True)
        last=path
finally:
    if live and p.poll()==None:request(root,tag,None)
    if p.poll()==None:p.wait(timeout=25)
