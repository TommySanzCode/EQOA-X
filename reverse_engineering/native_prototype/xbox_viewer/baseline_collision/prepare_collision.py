"""Expand the verified room206 collision fixture without changing scalar data/order."""
from pathlib import Path
import hashlib
import json
import math
import struct
from prepare_world import f32

HERE=Path(__file__).resolve().parent
SOURCE=HERE.parent/'collision_query'
HEADER_SHA='c3753063874163c490ee4cacdac0712d5b4f4ee54fa2821b8c3a6a78fe8e3f8a'
INPUT_SHA='6d1ed8d1d0afc38d3188f6af75960b8b8f692b9e5492e94ab0f8f7dff71870fe'


def h(data):return hashlib.sha256(data).hexdigest()


def generate():
    header=(SOURCE/'segment.hpp').read_bytes();assert h(header)==HEADER_SHA
    raw=(SOURCE/'inputs/room206.eqc').read_bytes();assert h(raw)==INPUT_SHA and len(raw)==45928
    assert struct.unpack_from('<8s6I',raw)==(b'EQCOLL1\0',1,206,1588,246,1096,0)
    vertices=list(struct.iter_unpack('<3f',raw[32:32+1588*12]))
    assert all(math.isfinite(x) and abs(x)<=1000000 for v in vertices for x in v)
    pos=32+1588*12;strips=list(struct.iter_unpack('<3I2i',raw[pos:pos+246*20]));pos+=246*20
    records=list(struct.iter_unpack('<4Ii',raw[pos:]));assert len(records)==1096
    first=0;ordinal=0;run=0;previous=None
    expanded=bytearray();lines=['/* Generated from hash-verified room206 EQCOLL1; original order and world coordinates. */',
        'static const eqoa_segment::Triangle eqoa_collision_triangles[] = {']
    for si,(start,count,group,key,tag) in enumerate(strips):
        assert start==first and count>=3 and start+count<=1588 and -32768<=tag<=32767
        assert si or key!=-1
        if si and key!=previous:run+=1
        assert group==run;previous=key
        for j in range(count-2):
            a,b,c,strip,ttag=records[ordinal]
            assert (a,b,c)==(start+j+(j&1),start+j+1-(j&1),start+j+2) and (strip,ttag)==(si,tag)
            values=vertices[a]+vertices[b]+vertices[c]
            expanded+=struct.pack('<9fh2xII',*values,tag,ordinal,si)
            parts=['{'+','.join(f32(x) for x in values[k:k+3])+'}' for k in (0,3,6)]
            lines.append('    {'+','.join(parts)+f',{tag},{ordinal},{si}'+'},')
            ordinal+=1
        first+=count
    assert first==1588 and ordinal==1096 and len(expanded)==52608
    probes=json.loads((SOURCE/'room206_probes.json').read_text())
    assert probes['provenance']['input_sha256']==INPUT_SHA and probes['grid']==21
    by_cell={(p['ix'],p['iz']):p for p in probes['probes']}
    cases=[]
    for cell,label in [((1,0),'edge column'),((10,10),'center column'),((0,0),'empty column')]:
        p=by_cell[cell]
        for direction in ('down','up'):
            ys=(probes['top'],probes['bottom']) if direction=='down' else (probes['bottom'],probes['top'])
            cases.append({'name':f'{label} {direction}','start':[p['x'],ys[0],p['z']],
                          'end':[p['x'],ys[1],p['z']]})
    cases += [{'name':'zero length','start':[5434.5,48,5294.5],'end':[5434.5,48,5294.5]},
              {'name':'outside room','start':[5600,100,5400],'end':[5600,0,5400]}]
    lines+=['};','static const EqoaCollisionProbe eqoa_collision_probes[] = {']
    probe_blob=bytearray()
    for case in cases:
        values=struct.unpack('<6f',struct.pack('<6f',*(case['start']+case['end'])))
        case['start']=list(values[:3]);case['end']=list(values[3:])
        probe_blob+=struct.pack('<6f',*values)
        lines.append('    {{'+','.join(f32(x) for x in values[:3])+'},{'+','.join(f32(x) for x in values[3:])+'}},')
    lines+=['};','static_assert(sizeof(eqoa_collision_probes)/sizeof(eqoa_collision_probes[0])==EQOA_COLLISION_FIXED_PROBES,"fixed probe count");',
        'static_assert(sizeof(eqoa_collision_triangles)/sizeof(eqoa_collision_triangles[0])==1096,"source triangle count");']
    folder=HERE/'collision_data';folder.mkdir(exist_ok=True)
    (folder/'room206.eqc').write_bytes(raw)
    (HERE/'collision_segment.hpp').write_bytes(header)
    (HERE/'collision_data.h').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    (HERE/'generated_blobs/collision.triangles.bin').write_bytes(expanded)
    (HERE/'generated_blobs/collision.probes.bin').write_bytes(probe_blob)
    report={'room':206,'source_helper':str(SOURCE/'segment.hpp'),'source_helper_sha256':HEADER_SHA,
        'source_input':str(SOURCE/'inputs/room206.eqc'),'source_input_sha256':INPUT_SHA,
        'source_input_manifest_sha256':h((SOURCE/'input_manifest.json').read_bytes()),
        'source_probe_report_sha256':h((SOURCE/'room206_probes.json').read_bytes()),
        'vertices':1588,'strips':246,'triangles':1096,'production_triangle_bytes':len(expanded),
        'production_triangle_sha256':h(expanded),'triangle_layout':'48 bytes: 9 float32, signed16 tag, 2 zero padding, u32 ordinal, u32 strip',
        'production_probe_bytes':len(probe_blob),'production_probe_sha256':h(probe_blob),
        'probes':cases,'generated_header_sha256':h((HERE/'collision_data.h').read_bytes()),
        'source_order_and_world_positions_preserved':True,'runtime_input_file_required':False,
        'query_dynamic_allocation_bytes':0,'cached_results_bytes':8*52,'xbox_runtime_tested':False}
    (folder/'provenance.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    return report


if __name__=='__main__':
    r=generate();print(json.dumps({'triangles':r['triangles'],'bytes':r['production_triangle_bytes'],'fixed_probes':len(r['probes'])}))
