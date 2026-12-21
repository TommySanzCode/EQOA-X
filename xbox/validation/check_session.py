"""Validate a Build 06 through 14a SESSION.TXT or locate the same numeric report in a stopped test profile."""
import argparse
import json
import mmap
from pathlib import Path
import re
from verify_release import check

HERE=Path(__file__).resolve().parent
REVISIONS=('06','06a','06b','06c','06d','06e','06f','06g','07a','07b','07c','07d','07e','08a','08b','08c','09a','11','12b','13b','14a')
HEADER=b'Frontiers original Xbox\r\nGraphics revision '
END=re.compile(rb'Worst frame triangles \d+\r\n')


def test_record(folder,revision="06"):
    # Only the isolated, uncompressed lab disk. This is a raw observation of
    # bytes written by the game, not a directory or recovery tool.
    folder=folder.resolve(strict=True)
    check(folder.is_relative_to(HERE/'runs') and folder.parent.name.startswith('local-'),
          'Expected an isolated test profile')
    check(not (folder/'active.pid').exists() and
          json.loads((folder/'status.json').read_text())['status']=='closed', 'Stop the test first')
    check(revision in REVISIONS,'Unknown graphics revision')
    target=HEADER+revision.encode('ascii')+b'\r\nLink '
    found=[]
    with (folder/'hdd.qcow2').open('rb') as f, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as disk:
        pos=0
        while True:
            pos=disk.find(target,pos)
            if pos<0:break
            fragment=disk[pos:pos+2048]
            end=END.search(fragment)
            if end:found.append(fragment[:end.end()])
            pos+=len(target)
    check(len(found)==1,'Expected one unambiguous lab record. Use the exported text file instead.')
    return found[0]


def parse(text):
    lines=text.decode('ascii').splitlines()
    check(len(lines)>2 and lines[0]=='Frontiers original Xbox' and
          lines[1] in {'Graphics revision '+r for r in REVISIONS},'Unsupported report')
    def values(label,width=1):
        matches=[s[len(label)+1:].strip() for s in lines if s.startswith(label+' ')]
        check(len(matches)==1,'Missing or repeated '+label)
        parts=matches[0].split()
        check(len(parts)==width and all(re.fullmatch('[0-9]+',q) for q in parts),'Bad '+label)
        return [int(q) for q in parts]
    def number(label):
        return values(label)[0]
    n=number('Intervals')
    elapsed=number('Elapsed ms')
    check(0<n<=1024 and elapsed,'No measured gameplay')
    fps=(10000*n+elapsed//2)//elapsed
    check(f'Gameplay FPS {fps//10}.{fps%10}' in lines,'Frame rate disagrees with elapsed time')
    median,p99,worst=(number(s) for s in ('Median ms','99th percentile ms','Worst ms'))
    stalls=number('Frames >= 100 ms')
    check(median<=p99<=worst and (worst>=100)==bool(stalls) and stalls<=n,'Inconsistent percentiles')
    names='network movement music sky scenery actors effects overlay HUD flip'.split()
    check('Order   '+' '.join(names) in lines,'Phase order')
    total=values('Totals',10)
    slow=values('Worst  ',10)
    check(all(t>=s for t,s in zip(total,slow)),'Bad phase totals')
    result=dict(revision=lines[1].split()[-1],intervals=n, elapsed_ms=elapsed, fps=fps/10, median_ms=median, p99_ms=p99,
                worst_ms=worst, stalls=stalls, errors=number('File read failures'),
                low_kib=number('Lowest sampled free KiB'), read_ms=number('Read ms'),
                wait_ms=number('GPU wait ms'), total_ms=dict(zip(names,total)),
                slow_ms=dict(zip(names,slow)))
    if result['revision']!='06':
        for name,label,slow in (('vblank','Vblank wait ms','Worst frame vblank ms'),
                                ('reset','Command reset ms','Worst frame command reset ms')):
            complete,one=number(label),number(slow)
            check(one<=complete,'Bad frame wait')
            result[name+'_ms']=complete
            result['slow_'+name+'_ms']=one
    for key in ('actor draws','scenery draws','vertices','triangles'):
        result['slow_'+key.replace(' ','_')]=number('Worst frame '+key)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    src=p.add_mutually_exclusive_group(required=True)
    src.add_argument('--profile',type=Path)
    src.add_argument('--file',type=Path)
    p.add_argument('--revision',choices=REVISIONS,help='Select a lab record or require an exact version')
    p.add_argument('--out',type=Path)
    args=p.parse_args()
    raw=test_record(args.profile,args.revision or '06') if args.profile else args.file.read_bytes()
    result=parse(raw)
    if args.revision:check(result['revision']==args.revision,'Different graphics revision')
    print(json.dumps(result,indent=2))
    if args.out:
        with args.out.open('x') as f:
            json.dump(result,f,indent=2)
            f.write('\n')
