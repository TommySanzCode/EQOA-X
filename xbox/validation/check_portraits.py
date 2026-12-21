"""Exercise the offline portrait fixture from its initial Human male Face row.
Capture the 11 creation rows, both bodies, then the fixed-depth A/B control.
This tests coverage and menu stability. Inspect the actual faces separately.
"""
from pathlib import Path
from hashlib import sha256
import argparse,json
from PIL import Image,ImageChops
from console_run import request

ROOT=Path(__file__).resolve().parent/'runs/boot-focus'
ROWS=('freeport','qeynos','ogre','troll','barbarian','darkelf','dwarf','elf','erudite','gnome','halfling')

def run(fixture,tag):
    state=json.loads((ROOT/tag/'status.json').read_text())
    disc=json.loads((ROOT/fixture/'build.json').read_text())
    if state['status']!='running' or disc['start']!='portrait' or state['sha256']!=disc['disc']:
        raise ValueError('Only the running offline portrait fixture is supported')
    folder=ROOT/tag/state['capture']
    report=folder/'frames-portraits.json'
    if report.exists():raise FileExistsError(report)
    labels=set()
    shots={}
    def shot(name,seq=''):
        path=Path(request(ROOT,tag,[dict(buttons=[v],hold=.131,gap=.147) for v in seq.split()]+[dict(hold=.2,gap=0)]))
        shots[name]=path.name
        report.write_text(json.dumps(shots,indent=2)+'\n')
        with Image.open(path) as f:return f.convert('RGB')
    def check(im):
        if im.size!=(640,480):raise ValueError(im.size)
        # Label includes race, sex and home city. Detect missed pad changes.
        key=sha256(im.crop((180,76,325,126)).tobytes()+im.crop((180,382,326,406)).tobytes()).hexdigest()
        if key in labels:raise AssertionError('Repeated character at '+list(shots)[-1])
        labels.add(key)
    first=shot('freeport-m')
    check(first)
    for n,row in enumerate(ROWS):
        a,b=('f','m') if n%2 else ('m','f')
        if n:check(shot(row+'-'+a,'up up up right down down down'))
        check(shot(row+'-'+b,'up up right down down'))
    shot('return','up up up right down right down down')
    shot('w-buffer','x x x x x')
    shot('z-buffer','x x x')
    verify(folder,disc['xbe'])

def verify(folder,xbe=None):
    shots=json.loads((folder/'frames-portraits.json').read_text())
    def read(name):
        with Image.open(folder/shots[name]) as im:return im.convert('RGB')
    labels=set()
    for row in ROWS:
        for sex in ('m','f'):
            im=read(row+'-'+sex)
            labels.add((im.crop((180,76,325,126)).tobytes(),im.crop((180,382,326,406)).tobytes()))
    first,again,wrong,restored=map(read,('freeport-m','return','w-buffer','z-buffer'))
    def changed(a,b,rect,tol=0):
        d=ImageChops.difference(a,b).crop(rect)
        return sum(1 for p in d.getdata() if max(p)>tol)
    menu=(0,32,350,420)
    chest=(426,151,563,362)
    # Compare only large changes in the portrait. The idle animation and
    # scene lighting keep moving while the pad cycles the render modes.
    result=dict(views=len(labels),capture=folder.name,xbe=xbe,images=shots,
                menu_cycle=changed(first,again,(0,32,350,128)),
                menu_ab=changed(again,wrong,menu)+changed(wrong,restored,menu),
                depth_ab=changed(again,wrong,chest,48),depth_return=changed(again,restored,chest,48))
    print({k:v for k,v in result.items() if k!='images'})
    if (len(labels)!=22 or result['menu_cycle'] or result['menu_ab'] or
        result['depth_ab']<4500 or result['depth_return']>result['depth_ab']/4):
        raise AssertionError('Check controller, graphics mode and captured images')
    report=folder/'depth-control.json'
    report.write_text(json.dumps(result,indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('fixture')
    p.add_argument('--replay',help='Analyze existing frames in the named capture')
    p.add_argument('--tag',default='cold')
    a=p.parse_args()
    if a.replay:
        disc=json.loads((ROOT/a.fixture/'build.json').read_text())
        folder=ROOT/a.tag/a.replay
        f=folder/'status.json'
        status=json.loads((f if f.is_file() else folder.parent/'status.json').read_text())
        if status['capture']!=folder.name or disc['start']!='portrait' or status['sha256']!=disc['disc']:
            raise ValueError('Fixture and capture hashes differ')
        if not f.is_file() and status['status']=='closed':
            f.write_text(json.dumps(status,indent=2)+'\n')
        verify(folder,disc['xbe'])
    else:run(a.fixture,a.tag)
