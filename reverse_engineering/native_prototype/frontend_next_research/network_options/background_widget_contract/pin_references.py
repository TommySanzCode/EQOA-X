"""Read-only GS interpretation references; never linked into port code."""
from pathlib import Path
import json,urllib.request
from source_tools import HERE,ROOT,sha
COMMIT='4cdda8d99ba12090bde7cfc58bb2bc410af75499'
def main():
    base=ROOT/'native_prototype/frontend_iteration5/gs_source/references'
    manifest=json.loads((base/'manifest.json').read_text());assert manifest['commit']==COMMIT
    names=('GSRegs.h','GSDrawScanline.cpp','GSRasterizer.cpp','GSVector4i.h','GSRendererSW.cpp')
    files=[]
    for name in names:
        row=next(r for r in manifest['files']if r['file']==name);p=base/name;assert sha(p.read_bytes())==row['sha256'];files.append(dict(path=str(p.relative_to(ROOT)),url=row['url'],sha256=row['sha256']))
    out=HERE/'references';out.mkdir(exist_ok=True);p=out/'GSState.cpp'
    url=f'https://raw.githubusercontent.com/PCSX2/pcsx2/{COMMIT}/pcsx2/GS/GSState.cpp'
    if not p.exists():
        with urllib.request.urlopen(url,timeout=30)as response:data=response.read()
        assert b'GIFPackedRegHandlerA_D'in data and b'r->A_D.ADDR & 0x7F'in data
        p.write_bytes(data)
    assert b'r->A_D.ADDR & 0x7F'in p.read_bytes()
    files.append(dict(path=str(p.relative_to(ROOT)),url=url,sha256=sha(p.read_bytes())))
    report=dict(commit=COMMIT,license='PCSX2 GPL-3.0-or-later; upstream SPDX headers retained. These are read-only interpretation references, never native link inputs.',files=files,
        interpretation='Raw NTGUI A+D selector high bit is retained in source packet evidence. The primary software GS reference dispatches ADDR &0x7f. TCC/TFX/filter/blend/CLAMP interpretation is a reference-backed inference, separate from original-instruction tests.')
    (HERE/'gs_reference_evidence.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(files=len(files),evidence_sha256=sha((HERE/'gs_reference_evidence.json').read_bytes()))))
if __name__=='__main__':main()
