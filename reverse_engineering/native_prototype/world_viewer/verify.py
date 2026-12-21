"""Run new native code only: malformed input checks and reproducible captures."""
from pathlib import Path
import hashlib
import json
import math
import struct
import subprocess

HERE=Path(__file__).resolve().parent
EXE=HERE/'bin/world_viewer.exe'
DATA=HERE/'data/room206.eqw'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def execute(arguments,success=True):
    result=subprocess.run([str(EXE),*arguments],capture_output=True,text=True,timeout=30)
    assert (result.returncode==0)==success,(arguments,result.returncode,result.stdout,result.stderr)
    return result


def bmp_rgba(path):
    data=path.read_bytes();assert data[:2]==b'BM'
    offset=struct.unpack_from('<I',data,10)[0]
    size,width,height,planes,bits,compression=struct.unpack_from('<IiiHHI',data,14)
    assert (size,planes,bits,compression)==(108,1,32,3) and width>0 and height>0
    assert struct.unpack_from('<4I',data,54)==(0xff0000,0xff00,0xff,0xff000000)
    assert len(data)==offset+width*height*4
    rgba=bytearray()
    for y in range(height-1,-1,-1):
        for b,g,r,a in struct.iter_unpack('<4B',data[offset+y*width*4:offset+(y+1)*width*4]):rgba.extend((r,g,b,a))
    return width,height,bytes(rgba)


def main():
    captures=HERE/'captures';captures.mkdir(exist_ok=True)
    checks=HERE/'checks';checks.mkdir(exist_ok=True)
    initial=sha(DATA);build=json.loads((HERE/'build_manifest.json').read_text())
    assert sha(EXE)==build['executable_sha256'] and initial==build['data_sha256']
    native=json.loads(execute(['--input',str(DATA),'--self-test']).stdout)
    assert native['status']=='pass' and native['checks']==43 and native['reader_rejected_mutations']==24
    invalid=[]
    for label,args in [('nan_camera',['--yaw','nan']),('overflow_width',['--width','4294967936']),
                       ('zero_height',['--height','0']),('extreme_pitch',['--pitch','90'])]:
        result=execute(['--input',str(DATA),'--capture',str(checks/'must_not_exist.bmp'),'--stats',str(checks/'must_not_exist.json'),*args],False)
        invalid.append({'case':label,'exit_code':result.returncode,'message':result.stderr.strip()})
    assert not (checks/'must_not_exist.bmp').exists() and not (checks/'must_not_exist.json').exists()
    source=DATA.read_bytes()
    for label,content in [('truncated',source[:-1]),('bad_magic',b'BADMAGIC'+source[8:])]:
        path=checks/(label+'.eqw');path.write_bytes(content)
        result=execute(['--input',str(path),'--validate-only'],False)
        invalid.append({'case':label,'exit_code':result.returncode,'message':result.stderr.strip()})
    recorded=[]
    for label,yaw,pitch in [('angle_035',35,28),('angle_145',145,32)]:
        bitmap=captures/(label+'.bmp');stats_path=captures/(label+'.json')
        args=['--input',str(DATA),'--capture',str(bitmap),'--stats',str(stats_path),'--yaw',str(yaw),'--pitch',str(pitch)]
        execute(args)
        outputs=[bitmap,stats_path,captures/(label+'.depth.f32'),captures/(label+'.triangle.u32')]
        hashes={p.name:sha(p) for p in outputs}
        execute(args)
        assert hashes=={p.name:sha(p) for p in outputs},'nondeterministic capture'
        stats=json.loads(stats_path.read_text());w,h,rgba=bmp_rgba(bitmap)
        depth=[v[0] for v in struct.iter_unpack('<f',outputs[2].read_bytes())]
        ids=[v[0] for v in struct.iter_unpack('<I',outputs[3].read_bytes())]
        assert len(depth)==len(ids)==w*h and (w,h)==(640,480)
        assert all(a==255 for a in rgba[3::4])
        visible=0;seen=set();maximum_roundoff=0
        for i,(z,triangle) in enumerate(zip(depth,ids)):
            if triangle==0xffffffff:
                assert z==math.inf and rgba[i*4:i*4+4]==bytes(stats['background_rgba'])
            else:
                assert triangle<1096 and math.isfinite(z) and stats['camera']['near']<=z<=stats['camera']['far']
                visible+=1;seen.add(triangle)
        assert visible==stats['visible_pixels'] and len(seen)==stats['visible_triangles']
        assert all(n>0 for n in stats['texture_visible_pixels']) and sum(stats['texture_visible_pixels'])==visible
        assert stats['vertices']==1670 and stats['triangles']==1096 and stats['textures']==5
        assert not stats['native_window_created'] and not stats['source_positions_modified']
        camera=stats['camera'];basis=[camera[k] for k in ('right','up','forward')]
        for i,a in enumerate(basis):
            for j,b in enumerate(basis):assert abs(sum(x*y for x,y in zip(a,b))-(1 if i==j else 0))<1e-12
        recorded.append({'label':label,'command':[str(EXE),*args],'files':[{'path':str(p.relative_to(HERE)),'bytes':p.stat().st_size,'sha256':sha(p)} for p in outputs],
                         'visible_pixels':visible,'visible_triangles':len(seen),'texture_visible_pixels':stats['texture_visible_pixels'],
                         'pixels_rgba_sha256':hashlib.sha256(rgba).hexdigest(),'repeat_capture_byte_identical':True})
    assert recorded[0]['pixels_rgba_sha256']!=recorded[1]['pixels_rgba_sha256']
    assert sha(DATA)==initial
    report={'status':'pass','native_self_tests':native,'rejected_cli_cases':invalid,'captures':recorded,
            'executable_sha256':sha(EXE),'data_sha256':initial,'source_sha256':{name:sha(HERE/name) for name in ('world.hpp','world_viewer.cpp','export_room.py')},
            'source_interchange_unchanged':True,'native_window_created':False,'original_client_or_xbox_executed':False,
            'limitations':'Implementation checks and native Windows diagnostic pixels; no PS2 or Xbox equivalence claim'}
    (HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':'pass','self_checks':43,'malformed_reader_cases':24,'rejected_cli_cases':len(invalid),
                      'capture_visible_pixels':[c['visible_pixels'] for c in recorded],'capture_byte_reproducible':True}))


if __name__=='__main__':main()
