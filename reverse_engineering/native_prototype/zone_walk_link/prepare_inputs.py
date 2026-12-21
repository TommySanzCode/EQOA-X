"""Pack the original LAVASTM environment trees and the selected cells' original collision triangles for ZWL1; no emulator or disk copy."""
from pathlib import Path
import hashlib,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;NATIVE=HERE.parent;ROOT=NATIVE.parent;ENV=NATIVE/'environment_scene';CELLS=ROOT/'asset_research'/(sys.argv[1] if len(sys.argv)>1 else 'world_zone_cells_examples')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    pins={}
    for directory in('environment_scene','room_input_mode3','heading_math','camera_transform','camera_projection'):
        seal=NATIVE/directory/'handoff.json';pins[str(seal)]=sha(seal)
        for name,record in json.loads(seal.read_text())['files'].items():
            path=NATIVE/directory/name;assert sha(path)==record['sha256'],path;pins[str(path)]=record['sha256']
    data=(ENV/'lavastm_environment.eqe').read_bytes();version,length,zones=struct.unpack_from('<3I',data,8);assert(version,zones)==(1,2)
    off=20;parts=[];counts=[]
    for i in range(3):
        if i:length,=struct.unpack_from('<I',data,off);off+=4
        n,l=struct.unpack_from('<2I',data,off);payload=data[off+8:off+length];assert len(payload)==24*n+(4 if i==0 else 8)*l
        parts.append(payload);counts.extend((n,l));off+=length
    assert off==len(data)
    doc=json.loads((CELLS/'decoded_zone_cells.json').read_text());files={f['file']:f for f in doc['files']}
    triangles=[];rooms=[];strip_base=0;ordinal=0
    for cell in doc['cells']:
        name=cell['collision']['eqc'];raw=(CELLS/name).read_bytes();assert sha(CELLS/name)==files[name]['sha256']==cell['collision']['eqc_sha256']
        v,room_index,nv,ns,nt=struct.unpack_from('<5I',raw,8);assert raw[:8]==b'EQCOLL1\0' and v==1 and room_index==cell['room']['index'] and struct.unpack_from('<I',raw,28)[0]==0
        vertices=[raw[32+12*i:44+12*i]for i in range(nv)];cursor=32+12*nv+20*ns
        for i in range(nt):
            a,b,c,strip,tag=struct.unpack_from('<4Ii',raw,cursor+20*i);assert max(a,b,c)<nv and strip<ns and -32768<=tag<=32767
            triangles.append(vertices[a]+vertices[b]+vertices[c]+struct.pack('<h2xII',tag,ordinal,strip_base+strip));ordinal+=1
        assert cursor+20*nt==len(raw);rooms.append(dict(room=room_index,triangles=nt,strips=ns,vertices=nv,eqc_sha256=files[name]['sha256']));strip_base+=ns;pins[str(CELLS/name)]=files[name]['sha256']
    parts.append(b''.join(triangles));assets=b''.join(parts);(HERE/'assets.bin').write_bytes(assets)
    names=('world_nodes','world_leaves','zone0_nodes','zone0_leaves','zone1_nodes','zone1_leaves')
    header='#pragma once\n#include <cstdint>\nextern "C" {extern const unsigned char rwl_assets[];}\n'
    for n,c in zip(names,counts):header+=f'constexpr unsigned rwl_{n}={c};\n'
    # Arena: assets, per-triangle boxes (24 bytes each), the 4,096-triangle scratch set, state and snapshots, rounded to a power of two.
    arena=max(1<<20,((len(assets)+len(triangles)*24+2*32767*48+262144)+(1<<20)-1)//(1<<20)*(1<<20))
    header+=f'constexpr unsigned rwl_triangle_count={len(triangles)},rwl_asset_bytes={len(assets)},rwl_arena_bytes={arena};\n'
    header+=f'constexpr unsigned rwl_cell_count={len(rooms)};\nconstexpr unsigned rwl_cell_rooms[]={{{",".join(str(r["room"]) for r in rooms)}}};\nconstexpr unsigned rwl_cell_triangles[]={{{",".join(str(r["triangles"]) for r in rooms)}}};\n'
    (HERE/'inputs.hpp').write_text(header)
    code='#include "inputs.hpp"\n#if defined(__i386__)\n#define SYMBOL "_"\n#else\n#define SYMBOL ""\n#endif\n'
    path=(HERE/'assets.bin').as_posix()
    code+='asm(".section .rdata,\\"dr\\"\\n.balign 16\\n.globl " SYMBOL "rwl_assets\\n" SYMBOL "rwl_assets:\\n.incbin \\"'+path+'\\"\\n");\n'
    (HERE/'inputs.cpp').write_text(code)
    for p in(HERE/'assets.bin',HERE/'inputs.hpp',HERE/'inputs.cpp',Path(__file__),ENV/'lavastm_environment.eqe',CELLS/'decoded_zone_cells.json',NATIVE/'sphere_query/sphere.hpp',NATIVE/'sphere_query/eqcoll_reader.hpp',ROOT/'asset_research/world_zone_cells_decoder.py'):pins[str(p)]=sha(p)
    report=dict(build_id='ZWL1-20260914-D',rooms=rooms,counts=dict(zip(names,counts)),triangles=len(triangles),asset_bytes=len(assets),parts_bytes=list(map(len,parts)),arena_bytes=arena,cells_source=str(CELLS),
      scope='Unchanged original LAVASTM world/zone BSP payloads and the selected cells\' original collision triangles in source order (ordinals and strip indices continue across cells); no rendered or PS2 runtime equivalence.',files=pins)
    (HERE/'input_manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:report[k]for k in('build_id','rooms','triangles','asset_bytes','parts_bytes')}))
if __name__=='__main__':main()
