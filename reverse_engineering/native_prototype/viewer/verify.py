"""Validate the portable export, reader failures and windowless native captures."""
from pathlib import Path
import hashlib
import json
import struct
import subprocess
import sys
from PIL import Image,ImageChops

HERE=Path(__file__).resolve().parent


def main():
    manifest=json.loads((HERE/'data/manifest.json').read_text())
    data=(HERE/'data/meshes.eqm').read_bytes()
    assert hashlib.sha256(data).hexdigest()==manifest['output_sha256']
    assert data[:8]==b'EQMESH1\0'
    version,count=struct.unpack_from('<II',data,8);assert version==1 and count==2
    offset=16;first_triangle_offset=None;vertex_total=triangle_total=0
    for info in manifest['meshes']:
        length,=struct.unpack_from('<I',data,offset);offset+=4
        assert data[offset:offset+length].decode('ascii')==info['label'];offset+=length
        nv,nt,source_offset=struct.unpack_from('<III',data,offset);offset+=12
        assert(nv,nt,source_offset)==(info['vertices'],info['triangles'],info['object_offset'])
        bounds=struct.unpack_from('<6f',data,offset);offset+=24
        assert list(bounds)==info['bounds_min']+info['bounds_max']
        source=Path(info['source_json']);assert hashlib.sha256(source.read_bytes()).hexdigest()==info['source_json_sha256']
        mesh=next(m for m in json.loads(source.read_text())['meshes'] if m['object_offset']==source_offset)
        for v in mesh['vertices']:
            fields=struct.unpack_from('<6f',data,offset);offset+=24
            assert list(fields[:3])==v['position']
            assert max(abs(a-b) for a,b in zip(fields[3:],v['normal']))<1e-6
        if first_triangle_offset is None:first_triangle_offset=offset
        for tri in mesh['triangles']:
            fields=struct.unpack_from('<4I',data,offset);offset+=16
            assert list(fields[:3])==tri['indices'] and fields[3]==tri['material']
        vertex_total+=nv;triangle_total+=nt
    assert offset==len(data)
    captures=HERE/'captures';captures.mkdir(exist_ok=True)
    executable=HERE/'bin/mesh_viewer.exe'
    command=[str(executable),'--mesh-file',str(HERE/'data/meshes.eqm')]
    runs=[]
    def run(args,expected=0):
        r=subprocess.run([str(executable),*args],text=True,capture_output=True,timeout=30)
        runs.append({'args':args,'exit_code':r.returncode,'stdout':r.stdout,'stderr':r.stderr})
        assert r.returncode==expected,r.stderr
    run(command[1:]+['--self-test'])
    for name,extra in [('source_geometry',[]),('wireframe',['--wireframe']),('rotated',['--yaw','1.2'])]:
        run(command[1:]+['--capture',str(captures/(name+'.bmp')),'--stats',str(captures/(name+'.json'))]+extra)
        stats=json.loads((captures/(name+'.json')).read_text())
        assert not stats['window_created'] and not stats['skinning'] and not stats['textures']
        assert [m['submitted_triangles'] for m in stats['meshes']]==[m['triangles'] for m in manifest['meshes']]
        assert all(m['near_plane_skipped']==0 for m in stats['meshes'])
    original=Image.open(captures/'source_geometry.bmp').convert('RGB')
    wire=Image.open(captures/'wireframe.bmp').convert('RGB')
    rotated=Image.open(captures/'rotated.bmp').convert('RGB')
    assert original.size==(1180,760)
    pixel_checks=[]
    for box in [(25,159,573,627),(603,159,1151,627)]:
        # Compare only the geometry viewport, excluding header text/status borders.
        wire_diff=ImageChops.difference(original.crop(box),wire.crop(box))
        orbit_diff=ImageChops.difference(original.crop(box),rotated.crop(box))
        wire_changed=sum(p!=(0,0,0) for p in wire_diff.getdata())
        orbit_changed=sum(p!=(0,0,0) for p in orbit_diff.getdata())
        assert wire_changed>200 and orbit_changed>200
        pixel_checks.append({'viewport':box,'wireframe_changed_pixels':wire_changed,'orbit_changed_pixels':orbit_changed})
    negative=HERE/'verification_inputs';negative.mkdir(exist_ok=True)
    truncated=negative/'truncated.eqm';truncated.write_bytes(data[:-9])
    run(['--mesh-file',str(truncated),'--self-test'],1)
    assert 'truncated' in runs[-1]['stderr']
    invalid=bytearray(data);struct.pack_into('<I',invalid,first_triangle_offset,0xffffffff)
    bad_index=negative/'bad_index.eqm';bad_index.write_bytes(invalid)
    run(['--mesh-file',str(bad_index),'--self-test'],1)
    assert 'triangle index' in runs[-1]['stderr']
    report={'purpose':'Native Windows decoded-source geometry diagnostic; no game/emulator/Xbox execution',
        'vertices_compared_to_source':vertex_total,'triangles_compared_to_source':triangle_total,
        'mesh_sha256':manifest['output_sha256'],
        'executable_sha256':hashlib.sha256(executable.read_bytes()).hexdigest(),
        'windowless_captures':True,'source_skinning_applied':False,'pixel_checks':pixel_checks,
        'runs':runs,'capture_hashes':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(captures.glob('*.bmp'))}}
    (HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('runs','capture_hashes')},indent=2))
    subprocess.run(['C:/Program Files/nodejs/node.exe',str(HERE/'verify_skin.js')],check=True)
    subprocess.run([sys.executable,'-B',str(HERE/'capture_skin.py')],check=True)


if __name__=='__main__':main()
