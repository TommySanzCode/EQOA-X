from pathlib import Path
import urllib.request,json,hashlib
HERE=Path(__file__).resolve().parent/'references';HERE.mkdir(exist_ok=True)
COMMIT='4cdda8d99ba12090bde7cfc58bb2bc410af75499'
paths=['pcsx2/GS/GSRegs.h','pcsx2/GS/Renderers/SW/GSRasterizer.cpp','pcsx2/GS/Renderers/Common/GSDevice.cpp','pcsx2/GS/Renderers/SW/GSDrawScanline.cpp','pcsx2/GS/GSVector4i.h','pcsx2/GS/Renderers/SW/GSRendererSW.cpp','pcsx2/GS/Renderers/SW/GSVertexSW.h','pcsx2/GS/GSLocalMemory.cpp','pcsx2/GS/GSBlock.h']
records=[]
for path in paths:
    url='https://raw.githubusercontent.com/PCSX2/pcsx2/'+COMMIT+'/'+path
    try:
        with urllib.request.urlopen(url,timeout=30) as response:data=response.read(2000000)
    except Exception as e:
        print(path,str(e));continue
    assert len(data)<2000000
    (HERE/Path(path).name).write_bytes(data)
    records.append({'url':url,'file':Path(path).name,'size':len(data),'sha256':hashlib.sha256(data).hexdigest()})
    print(path,len(data))
(HERE/'manifest.json').write_text(json.dumps({'purpose':'Read-only GS behavior reference; no source code copied into native helpers','license':'PCSX2 GPL-3.0-or-later, see upstream','commit':COMMIT,'files':records},indent=2)+'\n')
