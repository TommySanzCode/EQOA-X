"""Independent bounded audit of the animated diagnostic, never execute Xbox code.

Only this script's JSON report is written. Source geometry and bone samples are
read from decoded JSON and reconstructed independently of the package generator.
"""
from pathlib import Path
import argparse
import hashlib
import json
import math
import struct
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ASSETS = ROOT/'asset_research'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def f32(value):
    return struct.unpack('<f', struct.pack('<f', value))[0]


def flatten(rows):
    return [x for row in rows for x in row]


def floats_blob(values):
    require(all(math.isfinite(x) for x in values), 'Nonfinite reference value')
    return struct.pack('<'+'f'*len(values), *values)


def transform(q, scale, position):
    # SUPPORT 0x80E118/0x80E208: row vector convention, translation in row four.
    x,y,z,w=q
    sx,sy,sz=scale
    return [(1-2*(y*y+z*z))*sx,2*(x*y+w*z)*sx,2*(x*z-w*y)*sx,0,
            2*(x*y-w*z)*sy,(1-2*(x*x+z*z))*sy,2*(y*z+w*x)*sy,0,
            2*(x*z+w*y)*sz,2*(y*z-w*x)*sz,(1-2*(x*x+y*y))*sz,0,
            *position,1]


def multiply(a, b):
    out=[0.0]*16
    for r in range(4):
        for c in range(4):
            for k in range(4):
                out[4*r+c] += a[4*r+k]*b[4*k+c]
    return out


def inverse(m):
    a=[m[r*4:r*4+4]+[float(r==c) for c in range(4)] for r in range(4)]
    for c in range(4):
        pivot=max(range(c,4), key=lambda r:abs(a[r][c]))
        require(abs(a[pivot][c])>=1e-12,'Singular reference bind')
        a[c],a[pivot]=a[pivot],a[c]
        divisor=a[c][c]
        a[c]=[v/divisor for v in a[c]]
        for r in range(4):
            if r!=c:
                factor=a[r][c]
                a[r]=[a[r][k]-factor*a[c][k] for k in range(8)]
    return flatten([row[4:] for row in a])


def reference():
    mesh_path=ASSETS/'character_mesh_examples/char_sprite_0006aeb9.json'
    pose_path=ASSETS/'paired_animation_example.json'
    mesh=next(m for m in json.loads(mesh_path.read_text())['meshes'] if m['object_offset']==0x85a45)
    example=json.loads(pose_path.read_text())
    nodes=example['hierarchy']['nodes']
    clip=example['animations'][0]
    require(len(mesh['vertices'])==332 and len(nodes)==40 and
            clip['frame_count_per_track']==12,'Unexpected reference fixture counts')
    tracks={t['bone_index']:t for t in clip['tracks']}
    require(len(tracks)==40 and set(tracks)==set(range(40)), 'Incomplete or duplicate tracks')
    bind=[transform(n['bind_quaternion_xyzw'],[n['bind_scale']]*3,n['bind_position_xyz']) for n in nodes]
    inv=[inverse(m) for m in bind]
    frames=[]
    for frame in range(12):
        current=[]
        for i,node in enumerate(nodes):
            require(node['index']==i and -1<=node['parent']<i,'Invalid hierarchy order')
            sample=tracks[i]['frames'][frame]
            require(len(sample)==8 and all(math.isfinite(x) for x in sample),'Invalid authored sample')
            local=transform(sample[:4],[x*sample[4] for x in node['fix_scale_xyz']],sample[5:])
            current.append(local if node['parent']<0 else multiply(local,current[node['parent']]))
        frames.append(current)
    influence=[]
    for v in mesh['vertices']:
        bones,weights=v['bones'],v['weights_raw']
        require(len(bones)==len(weights)==4 and sum(weights)==127,'Invalid source influences')
        require(all(isinstance(w,int) and 0<=w<=127 for w in weights),'Invalid source weight')
        require(all(isinstance(b,int) and (0<=b<40 or b==255 and w==0)
                    for b,w in zip(bones,weights)),'Invalid source bone')
        packed=[round(x*127) for x in v['normal']]
        require(all(-128<=p<=127 and abs(p-x*127)<1e-8 for p,x in zip(packed,v['normal'])),
                'Diagnostic normal cannot restore signed bytes')
        influence.append((bones,weights,packed))
    influence_blob=b''.join(bytes(bones+weights)+struct.pack('<3bB',*normal,0)
                            for bones,weights,normal in influence)
    normal_scale=2**(-mesh['packing'][2])
    weight_scale=f32(1/127)
    matrix_arrays={'inverse_bind':floats_blob(flatten(inv)),
                   'bind':floats_blob(flatten(bind)),
                   'current_frames':floats_blob(flatten(flatten(frames)))}
    header=b'EQSKIN1\0'+struct.pack('<6I2f',1,0x85a45,332,40,12,10,normal_scale,weight_scale)
    expected=header+influence_blob+b''.join(matrix_arrays.values())
    saved_path=HERE.parent/'viewer/data/char_animation.eqs'
    saved=saved_path.read_bytes()
    require(saved==expected,'Independent source reconstruction differs from saved EQSKIN1 payload')
    manifest=json.loads((saved_path.parent/'skin_manifest.json').read_text())
    require(sha(saved)==manifest['sha256'],'EQSKIN1 manifest hash mismatch')
    for item in manifest['sources']:
        require(sha(Path(item['path']).read_bytes())==item['sha256'],'Recorded skin source hash mismatch')
    return {'mesh':mesh,'example':example,'bind':bind,'inverse_bind':inv,'frames':frames,
            'influence':influence,'influence_blob':influence_blob,'matrix_arrays':matrix_arrays,
            'normal_scale':normal_scale,'weight_scale':weight_scale,
            'proof':{'independent_python_source_reconstruction_exact':True,
                'skin_payload_bytes':len(saved),'skin_payload_sha256':sha(saved),
                'source_files':[{'path':str(p),'sha256':sha(p.read_bytes())} for p in (mesh_path,pose_path)],
                'influence_records':len(influence),'matrix_float32_values':sum(len(b) for b in matrix_arrays.values())//4,
                'vertices':332,'bones':40,'sampled_frames':12,'samples_per_second':10,
                'component_animation_ids':clip['component_animation_ids'],
                'normal_scale':normal_scale,'weight_scale':weight_scale,
                'authored_play_speed':clip['play_speed'],'authored_speed_applied':False,
                'baked_vertex_frames':False}}


def deform_reference(ref, current):
    """Independent double-precision scalar equation, not VU numeric emulation."""
    blends=[multiply(inv,cur) for inv,cur in zip(ref['inverse_bind'],current)]
    result=[]
    for vertex,(bones,weights,packed) in zip(ref['mesh']['vertices'],ref['influence']):
        p=vertex['position']+[1.0]
        n=[x*ref['normal_scale'] for x in packed]
        out_p,out_n=[0.0]*3,[0.0]*3
        for bone,raw_weight in zip(bones,weights):
            if raw_weight==0:
                continue
            matrix=blends[bone]
            weight=raw_weight*ref['weight_scale']
            for c in range(3):
                out_p[c] += sum(p[r]*matrix[4*r+c] for r in range(4))*weight
                out_n[c] += sum(n[r]*matrix[4*r+c] for r in range(3))*weight
        length=math.sqrt(sum(x*x for x in out_n))
        require(length>0 and all(math.isfinite(x) for x in out_p+out_n),
                'Invalid independent reference normal/position')
        result.append(out_p+[x/length for x in out_n])
    return result


def compare_math(ref, actual):
    require(actual['source']==actual['source_after'],'Host routine mutated source vertices')
    require(len(actual['source'])==332 and len(actual['frames'])==12,'Host output count mismatch')
    for source,vertex in zip(actual['source'],ref['mesh']['vertices']):
        require(len(source)==6,'Unexpected host source layout')
        for got,value in zip(source,vertex['position']+vertex['normal']):
            require(abs(got-f32(value))<=1e-8,'Host source differs from decoded geometry')
    max_position=max_normal=max_bind=max_unit=0.0
    comparisons=0
    for sample,pose in enumerate([ref['bind']]+ref['frames']):
        expected=deform_reference(ref,pose)
        got=actual['bind'] if sample==0 else actual['frames'][sample-1]
        require(len(got)==332,'Host sample vertex count mismatch')
        for i,(v,want) in enumerate(zip(got,expected)):
            require(len(v)==6 and all(math.isfinite(x) for x in v),'Nonfinite/invalid host vertex')
            for c in range(6):
                error=abs(v[c]-want[c])
                require(error<=2e-6,f'Scalar disagreement sample{sample}/vertex{i}/component{c}: {error}')
                comparisons+=1
                if c<3:
                    max_position=max(max_position,error)
                    if sample==0:
                        max_bind=max(max_bind,abs(v[c]-ref['mesh']['vertices'][i]['position'][c]))
                else:
                    max_normal=max(max_normal,error)
            max_unit=max(max_unit,abs(math.sqrt(sum(x*x for x in v[3:]))-1))
    require(max_bind<=2e-6 and max_unit<=2e-6,'Bind/unit-normal invariant failed')
    return {'scope':'New host C float32 routine against independent Python double; not Xbox or PS2 execution',
        'animated_vertices':3984,'bind_vertices':332,'numeric_component_comparisons':comparisons,
        'absolute_tolerance':2e-6,'max_position_error':max_position,'max_normal_error':max_normal,
        'max_bind_position_error':max_bind,'max_unit_normal_error':max_unit,
        'source_vertex_array_unchanged':True}


def locate_array(xbe, sections, blob, name):
    require(len(blob)>0,'Empty expected array')
    offset=xbe.find(blob)
    require(offset>=0,f'Expected {name} array missing from XBE')
    require(xbe.find(blob,offset+1)<0,f'Duplicate complete {name} array in XBE')
    matches=[s for s in sections if s['raw_offset']<=offset and offset+len(blob)<=s['raw_end']]
    require(len(matches)==1 and matches[0]['name'] in ('.rdata','.data'),
            f'{name} is not wholly inside one XBE data section')
    section=matches[0]
    return {'name':name,'bytes':len(blob),'sha256':sha(blob),'file_offset':offset,
            'virtual_address':section['virtual_address']+offset-section['raw_offset'],
            'section':section['name'],'complete_occurrences':1}


def geometry_arrays(xbe, sections):
    manifest_path=HERE.parent/'viewer/data/manifest.json'
    manifest=json.loads(manifest_path.read_text())
    out=[]
    for ordinal,item in enumerate(manifest['meshes']):
        path=Path(item['source_json'])
        require(sha(path.read_bytes())==item['source_json_sha256'],'Geometry source hash mismatch')
        mesh=next(m for m in json.loads(path.read_text())['meshes'] if m['object_offset']==item['object_offset'])
        require(mesh['payload_sha256']==item['source_payload_sha256'],'Geometry payload identity mismatch')
        vertices=floats_blob(flatten([v['position']+v['normal']+v['uv'] for v in mesh['vertices']]))
        flat=flatten([t['indices'] for t in mesh['triangles']])
        require(all(isinstance(i,int) and 0<=i<len(mesh['vertices']) for i in flat), 'Invalid triangle reference')
        require(len(flat)%2==0 and max(flat)<65536,'Unexpected packed triangle layout')
        indices=struct.pack('<'+'H'*len(flat),*flat)
        arrays=[locate_array(xbe,sections,vertices,f'mesh{ordinal}.vertices'),
                locate_array(xbe,sections,indices,f'mesh{ordinal}.indices')]
        require(vertices==(HERE/f'generated_blobs/mesh{ordinal}.vertices.bin').read_bytes(),
                'Generated vertex blob differs from independent source')
        require(indices==(HERE/f'generated_blobs/mesh{ordinal}.indices.bin').read_bytes(),
                'Generated index blob differs from independent source')
        out.append({'object_offset':mesh['object_offset'],'vertices':len(mesh['vertices']),
                    'triangles':len(mesh['triangles']),'source_json_sha256':sha(path.read_bytes()),'arrays':arrays})
    require(sum(m['vertices'] for m in out)==444 and sum(m['triangles'] for m in out)==302,
            'Unexpected geometry selection')
    return out


def compiled_skin_code(xbe, sections, known_arrays):
    """Find actual compiled function bytes, allowing only COFF relocation fields."""
    data=(HERE/'main.obj').read_bytes()
    machine,count,_,symbol_offset,symbol_count,opt,_=struct.unpack_from('<HHIIIHH',data)
    require(machine==0x14c and opt==0 and 0<count<100,'Unexpected bounded main.obj profile')
    strings=symbol_offset+18*symbol_count
    string_size=struct.unpack_from('<I',data,strings)[0]
    require(strings+string_size<=len(data),'Truncated COFF string table')
    symbols={}
    i=0
    while i<symbol_count:
        offset=symbol_offset+18*i
        name=data[offset:offset+8]
        if name[:4]==bytes(4):
            start=strings+struct.unpack('<I',name[4:])[0]
            require(strings+4<=start<strings+string_size,'Invalid COFF symbol name')
            name=data[start:data.index(b'\0',start,strings+string_size)]
        else:
            name=name.split(b'\0')[0]
        value,section,typ,storage,aux=struct.unpack_from('<IhHBB',data,offset+8)
        symbols[i]={'name':name.decode('ascii'),'value':value,'section':section,'type':typ}
        i+=1+aux
    matches=[s for s in symbols.values() if s['name']=='_eqoa_skin_vertices']
    require(len(matches)==1,'Missing/ambiguous compiled skin symbol')
    symbol=matches[0]
    sec_off=20+(symbol['section']-1)*40
    _,_,size,raw,reloc,_,reloc_count,_,flags=struct.unpack_from('<IIIIIIHHI',data,sec_off+8)
    require(raw+size<=len(data) and reloc+reloc_count*10<=len(data),'COFF section outside file')
    start=symbol['value']
    end=min([s['value'] for s in symbols.values() if s['section']==symbol['section'] and
             s['type']==0x20 and s['value']>start]+[size])
    body=data[raw+start:raw+end]
    mask=bytearray(b'\1'*len(body));fixups=[]
    for i in range(reloc_count):
        address,index,typ=struct.unpack_from('<IIH',data,reloc+i*10)
        if start<=address<end:
            require(address+4<=end and typ in (6,20) and index in symbols,'Unsupported skin COFF relocation')
            relative=address-start;mask[relative:relative+4]=bytes(4)
            fixups.append({'offset':relative,'type':typ,'symbol':symbols[index]['name'],
                           'coff_addend':struct.unpack_from('<I',body,relative)[0]})
    runs=[];i=0
    while i<len(body):
        if not mask[i]:
            i+=1;continue
        j=i
        while j<len(body) and mask[j]:j+=1
        runs.append((i,j));i=j
    a,b=max(runs,key=lambda r:r[1]-r[0])
    needle=body[a:b];found=[];search=0
    while True:
        at=xbe.find(needle,search)
        if at<0:break
        search=at+1;candidate=at-a
        if candidate>=0 and candidate+len(body)<=len(xbe) and all(
                not mask[k] or xbe[candidate+k]==body[k] for k in range(len(body))):
            found.append(candidate)
    require(len(found)==1,'Compiled skin routine not uniquely matched in XBE')
    offset=found[0]
    section=next((s for s in sections if s['raw_offset']<=offset and offset+len(body)<=s['raw_end']),None)
    require(section and section['executable'],'Compiled skin routine not wholly executable')
    va=section['virtual_address']+offset-section['raw_offset']
    staging_bases=[]
    for fixup in fixups:
        word=struct.unpack_from('<I',xbe,offset+fixup['offset'])[0]
        fixup['xbe_word']=word
        if fixup['symbol'] in known_arrays:
            require(fixup['type']==6 and word==known_arrays[fixup['symbol']]+fixup['coff_addend'],
                    'Compiled routine refers to an unexpected source array')
            fixup['known_array_address_checked']=True
        if fixup['symbol'].startswith('__real@'):
            bits=int(fixup['symbol'].split('@')[1],16)
            require(fixup['type']==6 and bits in (0x3c000000,0x3c010204),'Unexpected scalar constant')
            mapped=next((s for s in sections if s['virtual_address']<=word and word+4<=s['virtual_address']+s['raw_size']),None)
            require(mapped is not None,'Scalar constant is not file backed')
            raw=mapped['raw_offset']+word-mapped['virtual_address']
            require(struct.unpack_from('<I',xbe,raw)[0]==bits,'Compiled scalar constant differs')
            fixup['constant_bits_checked']=f'0x{bits:08x}'
        if fixup['symbol']=='_cpu_vertices':
            staging_bases.append(word-fixup['coff_addend'])
        if fixup['type']==20:
            signed=struct.unpack('<i',struct.pack('<I',word))[0]
            target=va+fixup['offset']+4+signed
            require(any(s['executable'] and s['virtual_address']<=target<s['virtual_address']+s['raw_size']
                        for s in sections),'Skin call relocation leaves executable code')
            fixup['relative_call_target']=target
    require(all(any(f['symbol']==name and f.get('known_array_address_checked') for f in fixups)
                for name in known_arrays),'Required compiled array reference missing')
    require(len(set(staging_bases))==1,'Compiled staging references disagree')
    staging=staging_bases[0]
    stage_section=next((s for s in sections if s['writable'] and s['virtual_address']<=staging
                        and staging+332*32<=s['virtual_end']),None)
    require(stage_section is not None,'CPU staging buffer does not fit writable virtual memory')
    return {'main_obj_sha256':sha(data),'symbol':symbol['name'],'coff_section_offset':start,
            'xbe_file_offset':offset,'xbe_virtual_address':va,'function_extent_bytes':len(body),
            'extent_note':'Last COFF function through section end; may include alignment padding.',
            'nonrelocated_bytes_compared':sum(mask),'coff_relocation_fields':fixups,
            'cpu_staging_buffer':{'address':staging,'bytes':332*32,'section':stage_section['name'],
                'fits_writable_virtual_extent':True,'gpu_contiguous_allocation_not_runtime_verified':True},
            'unique_compiled_bytes_match':True,'instructions_executed':False}


def package_audit(ref):
    sys.path.insert(0,str(ROOT/'tools'))
    from inspect_xbe import source_definitions, inspect_bytes
    xbe=(HERE/'bin/default.xbe').read_bytes()
    build=json.loads((HERE/'build.json').read_text())
    require(build['exit_code']==0 and sha(xbe)==build['xbe']['sha256'] and len(xbe)==build['xbe']['bytes'],
            'Final XBE does not match successful build record')
    for name,digest in build['source_sha256'].items():
        require(sha((HERE/name).read_bytes())==digest,f'Build source changed: {name}')
    definitions=source_definitions(ROOT/'vendor/nxdk')
    structure=inspect_bytes(xbe,definitions)
    geometry=geometry_arrays(xbe,structure['sections'])
    expected={'skin.influences':ref['influence_blob'],
              'skin.inverse_bind':ref['matrix_arrays']['inverse_bind'],
              'skin.current':ref['matrix_arrays']['current_frames']}
    arrays=[]
    for name,blob in expected.items():
        require(blob==(HERE/'generated_blobs'/f'{name}.bin').read_bytes(),f'Generated {name} differs from original JSON')
        arrays.append(locate_array(xbe,structure['sections'],blob,name))
    require(sha((HERE/'animation_data/char_animation.eqs').read_bytes())==ref['proof']['skin_payload_sha256'],
            'Retained source animation differs')
    known={'_eqoa_influences':arrays[0]['virtual_address'],
           '_eqoa_inverse_bind':arrays[1]['virtual_address'],
           '_eqoa_vertices_1':geometry[1]['arrays'][0]['virtual_address']}
    compiled=compiled_skin_code(xbe,structure['sections'],known)
    host=json.loads((HERE/'host_checks/verification.json').read_text())
    executable=HERE/'host_checks/skin_host.exe'
    require(sha(executable.read_bytes())==host['host_executable_sha256'],'Host harness hash changed')
    require(sha((HERE/'skin_math.h').read_bytes())==host['shared_c_header_sha256'], 'Host math header changed')
    require(sha((HERE/'skin_data.h').read_bytes())==host['generated_skin_header_sha256'],'Host data header changed')
    require(sha((HERE/'meshes.h').read_bytes())==host['mesh_header_sha256'],'Host mesh header changed')
    run=subprocess.run([str(executable)],capture_output=True,timeout=30,creationflags=0x08000000 if sys.platform=='win32' else 0)
    require(run.returncode==0,f'New host C harness failed: {run.stderr!r}')
    actual=json.loads(run.stdout)
    require(sha(run.stdout)==host['dump_sha256'],'Replayed host output differs from finalized record')
    math_report=compare_math(ref,actual)
    require(actual['uv_unchanged'] is True,'Host UV invariant failed')
    baseline=HERE/'baseline_static'
    require(sha((baseline/'bin/default.xbe').read_bytes())=='ea7258ee17e059914f68513b53a899b3e43423a9deeb0f6d5e4a3ccbc0fe6f21',
            'Static baseline XBE changed')
    require((baseline/'meshes.h').read_bytes()==(HERE/'meshes.h').read_bytes(),'Original geometry header changed')
    require('#include "skin_math.h"' in (HERE/'main.c').read_text() and
            '#include "skin_math.h"' in (HERE/'host_skin.c').read_text(),'Shared header not included by both paths')
    require('skin_math.h' in (HERE/'main.c.d').read_text(),'Target dependency file lacks shared header')
    require(build['target']=='i386-pc-win32' and build['cpu']=='pentium3' and build['fast_math'] is False,
            'Unexpected target/compiler arithmetic profile')
    require(all(flag in build['numerical_flags'] for flag in ('-ffp-contract=off','-msse','-mfpmath=sse')),
            'Expected target arithmetic flags absent')
    return {'status':'pass','purpose':'Independent animation data, compiled-code presence, host math and XBE structure audit',
            'xbox_runtime_tested':False,'ps2_runtime_tested':False,'source_reference':ref['proof'],
            'xbe_sha256':sha(xbe),'xbe_bytes':len(xbe),'geometry':geometry,
            'animation_arrays':arrays,'animation_array_bytes':sum(a['bytes'] for a in arrays),
            'production_matrix_float32_values':8320,'compiled_skin_routine':compiled,
            'host_math':math_report,'host_executable_sha256':sha(executable.read_bytes()),
            'host_output_sha256':sha(run.stdout),'host_uv_assertions_passed':True,
            'shared_math_header_sha256':host['shared_c_header_sha256'],'target_compile_flags':build['numerical_flags'],
            'animation_bounds':{'center':actual['animation_center'],'span':actual['animation_span']},
            'static_baseline_preserved':True,'source_mesh_header_unchanged':True,
            'buffer_order_review':{'method':'Manual source review, not GPU execution',
                'main_order':'pb_busy wait; CPU deformation; GPU memcpy; sfence; vertex-cache break; pb_end; per-frame attribute pointers; indexed draw',
                'sdk_flush_chain':'pb_end -> pb_start -> pb_cache_flush: sfence and NV_PFB_WC_CACHE trigger/wait',
                'no_concrete_missing_flush_identified':True,
                'sources':[{'path':str(p),'sha256':sha(p.read_bytes())} for p in
                    (HERE/'main.c',ROOT/'vendor/nxdk/lib/pbkit/pbkit.c',ROOT/'vendor/nxdk/lib/pbkit/nv_regs.h')]},
            'structure':structure,'inspector_sha256':sha((ROOT/'tools/inspect_xbe.py').read_bytes()),
            'audit_script_sha256':sha(Path(__file__).read_bytes()),
            'limits':['Actual XBE code/data were inspected but not executed.',
                'The same C math header was executed as a Windows host program; target compiler and hardware execution differ.',
                'No original VU/GS arithmetic, cycle timing, gameplay or server behavior reproduced.',
                'GPU-buffer ordering and cache handling reviewed in source only; no hardware render/capture validation.',
                'Ten stored samples per second are diagnostic; original slot speed/interpolation/LOD are not implemented.']}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-only',action='store_true')
    args=parser.parse_args()
    ref=reference()
    if args.reference_only:
        print(json.dumps(ref['proof'],indent=2))
        return
    report=package_audit(ref)
    (HERE/'animation_audit.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':report['status'],'xbe_sha256':report['xbe_sha256'],'xbe_bytes':report['xbe_bytes'],
        'animation_arrays_exact':len(report['animation_arrays']),'animation_array_bytes':report['animation_array_bytes'],
        'host_math':report['host_math'],'compiled_code_match':report['compiled_skin_routine']['unique_compiled_bytes_match'],
        'structural_checks_passed':report['structure']['structural_checks_passed'],'xbox_runtime_tested':False},indent=2))


if __name__=='__main__':
    main()
