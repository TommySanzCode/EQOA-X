"""Supplement the preserved notice evidence with exact text/layout callees."""
from pathlib import Path
import json,struct
from pin_source import HERE,ROOT,sha,save,va,extract_bodies
def main():
    inputs={}
    def read(path):b=(ROOT/path).read_bytes();inputs[path]=sha(b);return b
    raw=read('module_research/recovered_AUT/SUPPORT.REL');assert sha(raw)=='8940ab3962f6a6ab643d061b3504e28fc656451fa03c4d639a0e9681a0900cb5'
    elf=read('game_modules/CLIENT.analysis.elf');patches={p['source_offset']:p for p in json.loads(read('game_modules/CLIENT.analysis.patches.json'))if p['module']=='SUPPORT'}
    bodies=extract_bodies(read('decompiled/client_engine/decompiled.c').decode())
    sizes={int(c[0],16):int(c[2])for line in read('decompiled/client_engine/functions.tsv').decode().splitlines()[1:]if len(c:=line.split('\t'))>2}
    rows=[]
    for a in (0x8095c8,0x8c4d90,0x8c5770,0x8c5ec0,0x8c7040,0x8c4078,0x8c1e08):
        n=sizes[a];old=raw[a-0x800000:a-0x800000+n];norm=va(elf,a,n);changes=[]
        for i in range(0,n,4):
            value=struct.unpack_from('<I',old,i)[0];p=patches.get(a-0x800000+i)
            if p:assert p['old_word']==value;value=p['new_word'];changes.append(p)
            assert struct.unpack_from('<I',norm,i)[0]==value
        save(HERE/'source'/f'{a:08x}.original.bin',old);save(HERE/'source'/f'{a:08x}.analysis.bin',norm);save(HERE/'source'/f'{a:08x}.c',bodies[f'{a:08x}'])
        rows.append(dict(address=a,bytes=n,original_sha256=sha(old),analysis_sha256=sha(norm),relocations=changes))
    # Original Options child call supplies an actual empty UTF16 literal.
    setup=read('module_research/recovered_AUT/SETUP.REL');assert setup[0x83440:0x83442]==b'\0\0'
    options=read('native_prototype/frontend_runtime/options_source/options_focus.c').decode();assert 'SetTitle((VIUIWindow *)(param_1 + 0x1a8),&DAT_00483440)'in options
    save(HERE/'layout_source_evidence.json',json.dumps(dict(inputs=inputs,functions=rows,mismatches=0,
        notice_primary_sha256=sha((HERE/'source_evidence.json').read_bytes()),options_empty_title_rel_offset=0x83440,
        options_empty_title_bytes='0000',scope='Supplemental static source geometry/text evidence; actual renderer/PS2 execution unproven.'),indent=2)+'\n')
if __name__=='__main__':main()
