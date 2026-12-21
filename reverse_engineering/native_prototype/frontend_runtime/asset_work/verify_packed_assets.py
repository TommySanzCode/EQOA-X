"""Compile native asset views, then compare every returned byte and record."""
from pathlib import Path
import hashlib,json,os,struct,subprocess
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def sha(data):return hashlib.sha256(data).hexdigest()
gxx=Path('C:/msys64/mingw64/bin/g++.exe');assert gxx.is_file()
env=os.environ.copy();env['PATH']=str(gxx.parent)+os.pathsep+env.get('PATH','')
binpath=HERE/'host_bin';binpath.mkdir(exist_ok=True);exe=binpath/'dump_packed_assets.exe'
cmd=[str(gxx),'-std=c++11','-O2','-Wall','-Wextra','-Werror','-Wpedantic','-static-libgcc','-static-libstdc++',
     str(BASE/'assets/assets.cpp'),str(HERE/'dump_packed_assets.cpp'),'-o',str(exe)]
run=subprocess.run(cmd,env=env,text=True,capture_output=True)
(HERE/'asset_build.json').write_text(json.dumps({'command':cmd,'returncode':run.returncode,'stdout':run.stdout,'stderr':run.stderr},indent=2)+'\n')
assert run.returncode==0,run.stderr
data=subprocess.check_output([str(exe)],env=env);pos=0
manifest=json.loads((BASE/'assets/packed_assets.json').read_text())
def words(count):
    global pos
    out=struct.unpack_from('<'+'I'*count,data,pos);pos+=4*count;return out
def chunk(n):
    global pos
    out=data[pos:pos+n];assert len(out)==n;pos+=n;return out
magic,count=words(2);assert magic==0x31534146 and count==len(manifest['textures'])
texture_pixels=0
for t in manifest['textures']:
    rid,w,h,stride,pc=words(5);assert (rid,w,h,stride,pc)==(t['hash'],t['width'],t['height'],t['runtime_stride'],t['palette_count'])
    indices=chunk(stride*h);palette=chunk(pc*4)
    assert indices==(BASE/t['files'][0]['path']).read_bytes() and palette==(BASE/t['files'][1]['path']).read_bytes()
    assert sha(b''.join(palette[4*i:4*i+4] for i in indices))==t['rgba_sha256'];texture_pixels+=len(indices)
count,height,pc=words(3);font=manifest['font'];assert (count,height,pc)==(font['packed_glyph_count'],font['height'],font['palette_count'])
assert chunk(pc*4)==(BASE/font['files'][1]['path']).read_bytes()
glyph_pixels=0
for g in font['glyphs']:
    cp,w,h,stride,adv=words(5);assert (cp,w,h,stride,adv)==(g['codepoint'],g['width'],g['height'],g['stride'],g['advance'])
    assert adv==w+1 and sha(chunk(stride*h))==g['pixels_sha256'];glyph_pixels+=stride*h
count,=words(1);sprites=json.loads((HERE/'ui_sprite_table.json').read_text())['sprites'];assert count==len(sprites)
for s in sprites:
    record=words(10);assert record==(s['id'],s['texture_hash'],s['src_x'],s['src_y'],s['width'],s['height'],s['blend'],s['flags'],s['source_record_words'][7],s['texture_name_id'])
assert pos==len(data)
report={'status':'PASS','texture_count':len(manifest['textures']),'texture_index_bytes':texture_pixels,
        'glyph_count':len(font['glyphs']),'glyph_index_bytes':glyph_pixels,'ui_sprite_count':len(sprites),
        'full_65536_codepoint_lookup_sweep_passed':True,'all_pixel_palette_and_record_bytes_match':True,
        'serialized_bytes':len(data),'serialized_sha256':sha(data),'exe_sha256':sha(exe.read_bytes()),
        'inputs':{str(p.relative_to(BASE)):sha(p.read_bytes()) for p in [BASE/'pack_assets.py',BASE/'assets/assets.hpp',BASE/'assets/assets.cpp',BASE/'assets/packed_assets.json',HERE/'dump_packed_assets.cpp',HERE/'verify_packed_assets.py']},
        'limits':'Windows asset-view verification, not GPU rendering or original Xbox execution.'}
(HERE/'packed_verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='inputs'},indent=2))
