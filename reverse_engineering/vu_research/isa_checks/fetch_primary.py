"""Fetch bounded, revision-pinned public source files for a read-only ISA audit."""
from pathlib import Path
import hashlib
import json
import urllib.request

HERE=Path(__file__).resolve().parent
SOURCES={
 'pcsx2':('PCSX2/pcsx2','4cdda8d99ba12090bde7cfc58bb2bc410af75499',[
    'pcsx2/VU1microInterp.cpp','pcsx2/VUops.cpp','pcsx2/VUops.h',
    'pcsx2/DebugTools/DisVUmicro.h','pcsx2/DebugTools/DisVUops.h','pcsx2/VU.h','COPYING.GPLv3']),
 'binutils':('ps2dev/binutils-gdb','3eb45ea37f0efd498d1de3cf9562de07197aefa8',[
    'opcodes/dvp-opc.c','opcodes/dvp-dis.c','include/opcode/dvp.h','gas/config/tc-dvp.c','COPYING'])
}


def main():
    manifest=[]
    for name,(repository,revision,paths) in SOURCES.items():
        folder=HERE/'primary'/name;folder.mkdir(parents=True,exist_ok=True)
        for path in paths:
            url=f'https://raw.githubusercontent.com/{repository}/{revision}/{path}'
            output=folder/Path(path).name
            if output.exists(): data=output.read_bytes()
            else:
                with urllib.request.urlopen(url,timeout=30) as response:data=response.read(600001)
                assert len(data)<=600000,'bounded source limit exceeded'
                output.write_bytes(data)
            manifest.append({'repository':repository,'revision':revision,'path':path,'url':url,
                'local_path':str(output),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
    (HERE/'primary_sources.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'files':len(manifest),'bytes':sum(m['bytes'] for m in manifest)}))


if __name__=='__main__':main()
