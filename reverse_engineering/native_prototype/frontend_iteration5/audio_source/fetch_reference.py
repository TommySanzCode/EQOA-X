"""Pin upstream public SPU2 implementation references; no original game execution."""
from pathlib import Path
import hashlib,json,urllib.request
HERE=Path(__file__).resolve().parent
def get(url):
    return urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'EQOA-static-audio-study'}),timeout=30).read()
def main():
    out=HERE/'reference';out.mkdir(exist_ok=True)
    sha=json.loads(get('https://api.github.com/repos/PCSX2/pcsx2/commits/master'))['sha']
    rows=[]
    for path in ['pcsx2/SPU2/Mixer.cpp','pcsx2/SPU2/ADSR.cpp','pcsx2/SPU2/spu2sys.cpp','pcsx2/SPU2/interpolate_table.h','COPYING.GPLv3']:
        url=f'https://raw.githubusercontent.com/PCSX2/pcsx2/{sha}/{path}'
        data=get(url);name=path.rsplit('/',1)[-1];(out/name).write_bytes(data)
        rows.append({'path':path,'url':url,'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data)})
    url='https://raw.githubusercontent.com/ps2dev/ps2sdk/master/iop/sound/libsd/include/libsd.h'
    data=get(url);(out/'libsd_imports.h').write_bytes(data)
    rows.append({'path':'libsd_imports.h','url':url,'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data)})
    (out/'manifest.json').write_text(json.dumps({'pcsx2_commit':sha,'files':rows},indent=2)+'\n')
    print(sha)
if __name__=='__main__':main()
