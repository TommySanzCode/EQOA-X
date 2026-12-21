"""Capture two C++-skinned poses without a window; compare both viewports."""
from pathlib import Path
import hashlib
import json
import subprocess
from PIL import Image, ImageChops

HERE=Path(__file__).resolve().parent


def main():
    verification=json.loads((HERE/'skin_verification.json').read_text())
    frame=verification['distinct_capture_frame']
    executable=HERE/'bin/mesh_viewer.exe'
    assert hashlib.sha256(executable.read_bytes()).hexdigest()==verification['executable_sha256']
    args=[str(executable),'--mesh-file',str(HERE/'data/meshes.eqm'),'--skin-file',str(HERE/'data/char_animation.eqs')]
    captures=HERE/'captures';captures.mkdir(exist_ok=True)
    runs=[]
    for name,extra in [('skin_frame_00',['--frame','0']),
                       (f'skin_frame_{frame:02d}',['--frame',str(frame)]),
                       ('skin_source',['--source'])]:
        result=subprocess.run(args+extra+['--capture',str(captures/(name+'.bmp')),
                '--stats',str(captures/(name+'.json'))],text=True,capture_output=True,timeout=30)
        assert result.returncode==0,result.stderr
        stats=json.loads((captures/(name+'.json')).read_text())
        assert stats['window_created'] is False and stats['interpolation'] is False
        assert stats['skinning']==(name!='skin_source')
        assert [m['submitted_triangles'] for m in stats['meshes']]==[90,212]
        assert all(m['near_plane_skipped']==0 for m in stats['meshes'])
        runs.append({'name':name,'stdout':result.stdout.strip(),'stats':stats,
                     'sha256':hashlib.sha256((captures/(name+'.bmp')).read_bytes()).hexdigest()})
    first=Image.open(captures/'skin_frame_00.bmp').convert('RGB')
    second=Image.open(captures/f'skin_frame_{frame:02d}.bmp').convert('RGB')
    source=Image.open(captures/'skin_source.bmp').convert('RGB')
    original=Image.open(captures/'source_geometry.bmp').convert('RGB')
    def changed(a,b,box):
        return sum(p!=(0,0,0) for p in ImageChops.difference(a.crop(box),b.crop(box)).getdata())
    debug=(25,159,573,627);character=(603,159,1151,627)
    assert changed(first,second,debug)==0
    assert changed(first,source,debug)==0
    assert changed(source,original,debug)==0 and changed(source,original,character)==0
    motion_pixels=changed(first,second,character);assert motion_pixels>200
    source_pixels=changed(first,source,character);assert source_pixels>1000
    report={'status':'pass','window_created':False,'capture_frames':[0,frame],
            'character_motion_pixels':motion_pixels,'character_source_difference_pixels':source_pixels,
            'debug_viewport_unchanged':True,'source_viewport_matches_original':True,'captures':runs}
    (HERE/'skin_capture_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='captures'},indent=2))


if __name__=='__main__':main()
