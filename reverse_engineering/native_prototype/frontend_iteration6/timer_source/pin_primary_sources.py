"""Record primary hardware interpretation references; retain hashes, not code."""
import hashlib,json,urllib.request
from datetime import datetime,timezone
from pathlib import Path
HERE=Path(__file__).resolve().parent
def fetch(url):
    req=urllib.request.Request(url,headers={'User-Agent':'EQOA-local-source-research'})
    return urllib.request.urlopen(req,timeout=30).read()
def main():
    records=[]
    for repo,path in [('ps2dev/ps2sdk','ee/kernel/include/timer.h'),
                      ('ps2dev/ps2sdk','common/include/libmc-common.h'),
                      ('PCSX2/pcsx2','pcsx2/Counters.cpp')]:
        commits=json.loads(fetch(f'https://api.github.com/repos/{repo}/commits?path={path}&per_page=1'))
        commit=commits[0]['sha'];url=f'https://raw.githubusercontent.com/{repo}/{commit}/{path}'
        raw=fetch(url);records.append(dict(repository=repo,path=path,commit=commit,url=url,
            sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw)))
    report={'retrieved_utc':datetime.now(timezone.utc).isoformat(),'sources':records,
            'scope':'Reference hashes only. No repository source copied into the draft implementation.'}
    (HERE/'primary_source_pins.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
if __name__=='__main__':main()
