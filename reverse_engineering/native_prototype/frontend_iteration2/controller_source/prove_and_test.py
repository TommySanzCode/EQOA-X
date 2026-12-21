"""Static original-word proof and authored controller-startup host checks.

Only this new controller_source output directory is written. No original code
or Xbox target is executed.
"""
from pathlib import Path
import csv, hashlib, json, os, re, struct, subprocess
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;ROOT=HERE.parents[2]
def sha(data):return hashlib.sha256(data).hexdigest()
def main():
    source=ROOT/'native_prototype/front_end_fidelity/source_work'
    paths=[ROOT/'module_research/recovered_AUT/SETUP.REL',source/'SETUP.analysis.elf',source/'SETUP.analysis.patches.json',source/'decompiled_callbacks/decompiled.c',source/'decompiled_callbacks/functions.tsv']
    raw=paths[0].read_bytes();elf=paths[1].read_bytes()
    patches={p['source_offset']:p for p in json.loads(paths[2].read_text())if p['module']=='SETUP'}
    ph=struct.unpack_from('<I',elf,28)[0];size,n=struct.unpack_from('<HH',elf,42)
    seg=next(x for x in [struct.unpack_from('<8I',elf,ph+i*size)for i in range(n)]if x[0]==1 and x[2]==0x400000)
    sizes={int(x['address'],16):int(x['body_bytes'])for x in csv.DictReader(paths[4].open(),delimiter='\t')}
    text=paths[3].read_text();markers=list(re.finditer(r'/\* ===== ([0-9a-f]{8}) (.*?) ===== \*/',text))
    blocks={int(m[1],16):text[m.start():markers[i+1].start()if i+1<len(markers)else len(text)]for i,m in enumerate(markers)}
    records=[];focus=[]
    for va in [0x401000,0x401658,0x4066d0,0x406720,0x409480,0x409510,0x409518,0x409520,0x4096d8,0x4096e0,0x409748]:
        off=va-0x400000;nb=8 if va==0x4096d8 else sizes[va];b=raw[off:off+nb];relocs=[]
        for k in range(0,nb,4):
            word=struct.unpack_from('<I',b,k)[0];expected=word
            if off+k in patches:
                p=patches[off+k];assert p['old_word']==word;expected=p['new_word'];relocs.append(p)
            assert struct.unpack_from('<I',elf,seg[1]+off+k)[0]==expected,(hex(va+k),'source mismatch')
        (HERE/f'{va:08x}.original.bin').write_bytes(b)
        records.append({'address':hex(va),'original_offset':off,'bytes':nb,'sha256':sha(b),'relocations':relocs})
        if va in blocks:focus.append(blocks[va])
    assert raw[0x96d8:0x96e0]==struct.pack('<II',0x03e00008,0)
    (HERE/'controller_focus.c').write_text('\n'.join(focus))
    table=[]
    for k in range(0,0x38,4):
        off=0x82ac8+k;word=struct.unpack_from('<I',raw,off)[0];expected=word
        if off in patches:assert patches[off]['old_word']==word;expected=patches[off]['new_word']
        assert struct.unpack_from('<I',elf,seg[1]+off)[0]==expected
        table.append({'offset':k,'original':hex(word),'relocated':hex(expected)})
    wordpath=ROOT/'native_prototype/front_end_fidelity/asset_work/WORDS.original.txt'
    word=wordpath.read_bytes().decode('utf-8-sig').splitlines()[0x716-1]
    implementation=BASE/'native/controller_startup.cpp'
    actual=re.search(r'controller_notice_word\(\)\{return ("[^"]*");\}',implementation.read_text())[1]
    assert json.loads(actual)==word
    assert raw[0x82ac0:0x82ac6]==b'|x %S\0'
    (HERE/'controller_word.original.txt').write_text(word,encoding='utf-8',newline='')
    proof={'status':'passed','inputs':{str(p.relative_to(ROOT)):sha(p.read_bytes())for p in paths+[wordpath]},'functions':records,
        'original_words':sum(r['bytes']//4 for r in records),'relocation_words':sum(len(r['relocations'])for r in records),
        'vtable':table,'word':{'id':'0x716','text':word,'utf8_sha256':sha(word.encode())},'footer_template':'|x %S',
        'scope':'Original SETUP startup/notice and manager bytes; no original execution.'}
    (HERE/'source.json').write_text(json.dumps(proof,indent=2)+'\n')
    out=HERE/'host';out.mkdir(exist_ok=True)
    compiler='C:/msys64/mingw64/bin/g++.exe';env=os.environ.copy();env['PATH']=str(Path(compiler).parent)+';'+env['PATH'];exe=out/'controller_startup_test.exe'
    command=[compiler,'-std=c++11','-O2','-Wall','-Wextra','-Werror','-static',str(HERE/'controller_startup_test.cpp'),str(implementation),'-o',str(exe)]
    build=subprocess.run(command,env=env,capture_output=True,text=True);(out/'build.log').write_text(build.stdout+build.stderr);assert build.returncode==0,build.stderr
    run=subprocess.run([str(exe)],env=env,capture_output=True,text=True);(out/'test.log').write_text(run.stdout+run.stderr);assert run.returncode==0,run.stderr
    result=json.loads(run.stdout);result.update({'source_original_words':proof['original_words'],'source_relocations':proof['relocation_words'],'exact_word_utf8_bytes':len(word.encode()),'command':command,
        'pins':{str(p.relative_to(BASE)):sha(p.read_bytes())for p in [implementation,BASE/'native/controller_startup.hpp',HERE/'controller_startup_test.cpp',Path(__file__),HERE/'source.json',exe]},
        'limits':['Authored host tests only; no original or Xbox target execution.','Read/Vblank and final supported-state callbacks remain actual platform obligations.']})
    (HERE/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:result[k]for k in ['status','checks','source_original_words','source_relocations','exact_word_utf8_bytes']}))
if __name__=='__main__':main()
