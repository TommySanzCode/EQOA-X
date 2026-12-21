"""Copy the pinned sphere helper and choose fixed radius-one source probes."""
from pathlib import Path
import hashlib
import json
import struct
from prepare_world import f32

HERE=Path(__file__).resolve().parent
SOURCE=HERE.parent/'sphere_query'
HEADER_SHA='fdddc661053984da998a1d8f7f2a69f0c1d1d8cc93622b7de629a13d84d1a090'
INPUT_SHA='6d1ed8d1d0afc38d3188f6af75960b8b8f692b9e5492e94ab0f8f7dff71870fe'


def h(data):return hashlib.sha256(data).hexdigest()


def generate():
    header=(SOURCE/'sphere.hpp').read_bytes();assert h(header)==HEADER_SHA
    original=(SOURCE/'inputs/room206.eqc').read_bytes();assert h(original)==INPUT_SHA
    assert original==(HERE/'collision_data/room206.eqc').read_bytes()
    data=json.loads((SOURCE/'room206_probes.json').read_text())
    assert data['grid']==21 and data['radius']==1
    cases=[]
    for direction in ('down','up'):
        for feature in ('face','edge','vertex','none'):
            p=next(p for p in data['probes'] if p[direction]['feature']==feature)
            ys=(data['top'],data['bottom']) if direction=='down' else (data['bottom'],data['top'])
            values=struct.unpack('<7f',struct.pack('<7f',p['x'],ys[0],p['z'],p['x'],ys[1],p['z'],1))
            cases.append({'name':f'{direction} {feature}','source_cell':[p['ix'],p['iz']],
                'start':list(values[:3]),'end':list(values[3:6]),'radius':values[6],
                'selection_feature':feature,'selection_only_expected_result_not_packaged':True})
    blob=b''.join(struct.pack('<7f',*(p['start']+p['end']+[p['radius']])) for p in cases)
    assert len(blob)==224
    lines=['/* Generated source-sampled endpoints/radius only; no expected results embedded. */',
           'static const EqoaSphereProbe eqoa_sphere_probes[] = {']
    for p in cases:
        lines.append('    {{'+','.join(f32(x) for x in p['start'])+'},{'+','.join(f32(x) for x in p['end'])+'},'+f32(p['radius'])+'},')
    lines+=['};','static_assert(sizeof(eqoa_sphere_probes)==8*28,"sphere probe byte count");']
    (HERE/'sphere_helper.hpp').write_bytes(header)
    (HERE/'sphere_data.h').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    (HERE/'generated_blobs/sphere.probes.bin').write_bytes(blob)
    folder=HERE/'sphere_data';folder.mkdir(exist_ok=True)
    report={'source_helper':str(SOURCE/'sphere.hpp'),'source_helper_sha256':HEADER_SHA,
        'source_input_sha256':INPUT_SHA,'source_probe_report_sha256':h((SOURCE/'room206_probes.json').read_bytes()),
        'source_host_executable_sha256':h((SOURCE/'bin/sphere_query.exe').read_bytes()),
        'probe_layout':'7 float32: start3, end3, radius','probe_bytes':224,'probe_sha256':h(blob),
        'probes':cases,'generated_header_sha256':h((HERE/'sphere_data.h').read_bytes()),
        'triangle_source':'Existing unique segment const array via size-checked read-only C accessor',
        'triangle_storage':'One-time memcpy into distinct typed sphere Triangle[1096], no cross-type reads',
        'typed_triangle_cache_bytes':52608,'result_cache_bytes':8*72,
        'cache_ready_count_and_page_bytes':12,'new_gpu_allocation_bytes':0,'new_heap_allocation_bytes':0,
        'xbox_runtime_tested':False}
    (folder/'provenance.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    return report


if __name__=='__main__':
    r=generate();print(json.dumps({'probes':len(r['probes']),'probe_bytes':r['probe_bytes'],'typed_cache_bytes':r['typed_triangle_cache_bytes']}))
