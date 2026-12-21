"""Keep the offline hardware report reader in step with check_session.py."""
import argparse,json,subprocess
from pathlib import Path
from check_session import parse,test_record
from test_session import report

READER=Path(__file__).parent/'field_report/session.js'


def run(profile=None,revision='06f'):
    items=[report('06'+suffix) for suffix in ('','a','b','c','d','e','f','g')]
    items.extend([report('07a'),report('07b'),report('07c'),report('07d'),report('07e'),report('08a'),report('08b'),report('08c'),report('09a'),report('11'),report('12b'),report('13b'),report('14a')])
    if profile:items.append(test_record(profile,revision))
    expected=[parse(x) for x in items]
    r=report('06f')
    bad=[r.replace(b'FPS 30.0',b'FPS 30.1'),report('06x'),report('08z'),r[:43],r+r,r.replace(b'Worst ms 55',b'Worst ms 51'),
         report('08b').replace(b'Vblank wait ms',b'Blank wait ms'), report('08d'),
         report('08c').replace(b'Worst frame command reset ms 2',b'Worst frame command reset ms 7'),
         r.replace(b'Intervals 30',b'Intervals 0'),r.replace(b'reset ms 2',b'reset ms 7'),
         r.replace(b'Worst frame triangles 4050',b'Worst frame triangles abc'),
         r.replace(b'actors',b'another'),r.replace(b'Worst   1',b'Worst   400'),
         r.replace(b'Frames >= 100 ms 0',b'Frames >= 100 ms 1'),
         r.replace(b'File read failures 0',b'File read failures 9.5'),r+b'\0',r*100]
    expected.extend([None]*len(bad))
    js="""const parse=require(process.argv[1]),fs=require('fs')
    const values=JSON.parse(fs.readFileSync(0,'utf8')).map(text=>{
      try{return parse(text)}catch{return null}
    })
    process.stdout.write(JSON.stringify(values))"""
    result=json.loads(subprocess.check_output(['node','-e',js,str(READER.resolve())],
        input=json.dumps([x.decode('ascii') for x in items+bad]).encode('ascii')))
    if result!=expected:
        raise ValueError('Reader cases '+str([i for i,(a,b) in enumerate(zip(result,expected,strict=True)) if a!=b]))
    print('Matched',len(items),'reports and rejected',len(bad),'invalid inputs')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--profile',type=Path,help='Optional isolated, stopped emulator profile')
    p.add_argument('--revision',default='06f')
    a=p.parse_args()
    run(a.profile,a.revision)
