from pathlib import Path
import hashlib,json,urllib.request
HERE=Path(__file__).resolve().parent
COMMIT='4cdda8d99ba12090bde7cfc58bb2bc410af75499'
URL=f'https://raw.githubusercontent.com/PCSX2/pcsx2/{COMMIT}/pcsx2/FPU.cpp'
def main():
    folder=HERE/'reference';folder.mkdir(exist_ok=True);p=folder/'FPU.cpp'
    if not p.exists():
        raw=urllib.request.urlopen(URL,timeout=30).read()
        with p.open('xb')as stream:stream.write(raw)
    raw=p.read_bytes();text=raw.decode();assert 'void CVT_W()'in text and '_FdValSl_ = (s32)_FsValf_'in text
    report=dict(url=URL,commit=COMMIT,sha256=hashlib.sha256(raw).hexdigest(),path='reference/FPU.cpp',
        scope='Independent open-source emulator reference for bounded finite CVT.W.S truncation; not an actual PS2 execution. Other arithmetic keeps documented binary32 model limitations.')
    (HERE/'reference.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
