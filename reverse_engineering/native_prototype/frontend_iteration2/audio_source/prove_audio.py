"""Normalize original SUPPORT words and compare original IOP instruction bytes."""
from pathlib import Path
import hashlib,json,re,struct,csv
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
SUPPORT=[0x8c42f0,0x8c4360,0x8c4608,0x8b68d8,0x8b6d48,0x8b7588,0x8b7988,0x8b7c48,0x8b7eb8,0x8b8280,0x8b8328,0x8b8458,0x8b85f8,0x8b8640,0x8b8750,0x8b8798,0x8b87d8,0x8b9490,0x8b95f8,0x8b9778,0x852f68]
IOP=[0x17a4,0x1c5c,0x20f8,0x250c,0x2a38,0x2c48,0x2ca4,0x2dbc,0x3104,0x3e3c,0x3e78,0x3ec0,0x3efc,0x3f38,0x3f74,0x4eac,0x5164,0x888c]
LIB=[0x1648,0x3670,0x4014,0x456c]
def sha(b):return hashlib.sha256(b).hexdigest()
def blocks(p):
    s=p.read_text();ms=list(re.finditer(r'/\* ===== ([0-9a-f]{8}) (.*?) ===== \*/',s));return {int(m[1],16):s[m.start():ms[i+1].start()if i+1<len(ms)else len(s)]for i,m in enumerate(ms)}
def sizes(p):return{int(x['address'],16):int(x['body_bytes'])for x in csv.DictReader(p.open(),delimiter='\t')}
def main():
    proof=[];focus=[];files={}
    def read(path):b=(ROOT/path).read_bytes();files[path]=sha(b);return b
    sup=read('module_research/recovered_AUT/SUPPORT.REL');elf=read('game_modules/CLIENT.analysis.elf');patches=json.loads(read('game_modules/CLIENT.analysis.patches.json'));patch={(p['module'],p['source_offset']):p for p in patches}
    ph=struct.unpack_from('<I',elf,28)[0];sz,n=struct.unpack_from('<HH',elf,42);segments=[struct.unpack_from('<8I',elf,ph+i*sz)for i in range(n)]
    bs=blocks(ROOT/'decompiled/client_engine/decompiled.c');ss=sizes(ROOT/'decompiled/client_engine/functions.tsv')
    for va in SUPPORT:
        assert va in ss,hex(va)
        n=ss[va];off=va-0x800000;original=sup[off:off+n];sg=next(s for s in segments if s[0]==1 and s[2]<=va< s[2]+s[4]);norm=elf[sg[1]+va-sg[2]:sg[1]+va-sg[2]+n];ps=[]
        for i in range(0,n,4):
            old=struct.unpack_from('<I',original,i)[0];p=patch.get(('SUPPORT',off+i));expected=old
            if p:assert old==p['old_word'];expected=p['new_word'];ps.append(p)
            assert struct.unpack_from('<I',norm,i)[0]==expected,hex(va+i)
        (HERE/f'support_{va:08x}.original.bin').write_bytes(original);focus.append(bs[va]);proof.append({'module':'SUPPORT','address':hex(va),'offset':hex(off),'bytes':n,'sha256':sha(original),'relocations':ps})
    (HERE/'support_focus.c').write_text('\n'.join(focus));focus=[]
    xm_sizes=sizes(HERE/'decompiled/functions.tsv')
    full_iop=sorted(set(IOP+[a for a in xm_sizes if 0x3e3c<=a<=0x8c80]))
    for module,local,addresses in [('extracted/MODULES2/SNDDRV.IRX','decompiled',full_iop),('extracted/MODULES/LIBSD.IRX','libsd',LIB)]:
        blob=read(module);shoff=struct.unpack_from('<I',blob,32)[0];sz,n,names=struct.unpack_from('<HHH',blob,46);sections=[struct.unpack_from('<10I',blob,shoff+i*sz)for i in range(n)]
        section=next(s for s in sections if s[2]&4);bs=blocks(HERE/local/'decompiled.c');ss=sizes(HERE/local/'functions.tsv');ins={int(x['address'],16):x for x in csv.DictReader((HERE/local/'instructions.tsv').open(),delimiter='\t')}
        for a in addresses:
            n=ss[a];off=section[4]+a-section[3];original=blob[off:off+n];checked=0
            for pc in range(a,a+n,4):
                if pc not in ins:continue # Ghidra body may contain a switch-table data range.
                actual=bytes.fromhex(ins[pc]['bytes']);assert actual==blob[section[4]+pc-section[3]:section[4]+pc-section[3]+4],(module,hex(pc));checked+=1
            name=('driver'if local=='decompiled'else'libsd')+f'_{a:08x}.original.bin';(HERE/name).write_bytes(original);focus.append(bs[a]);proof.append({'module':module,'address':hex(a),'file_offset':hex(off),'bytes':n,'checked_words':checked,'sha256':sha(original)})
    (HERE/'iop_focus.c').write_text('\n'.join(focus))
    old=ROOT/'native_prototype/front_end_fidelity/source_work';setup=read('module_research/recovered_AUT/SETUP.REL');se=read('native_prototype/front_end_fidelity/source_work/SETUP.analysis.elf');sp=json.loads(read('native_prototype/front_end_fidelity/source_work/SETUP.analysis.patches.json'));sp={p['source_offset']:p for p in sp if p['module']=='SETUP'}
    ph=struct.unpack_from('<I',se,28)[0];psz,pn=struct.unpack_from('<HH',se,42);sg=next(s for s in [struct.unpack_from('<8I',se,ph+i*psz)for i in range(pn)]if s[0]==1 and s[2]==0x400000)
    bs=blocks(old/'decompiled/decompiled.c');ss=sizes(old/'decompiled/functions.tsv');focus=[]
    for off in [0x14f0,0x1658,0x3868,0x3910]:
        a=0x400000+off;n=ss[a];raw=setup[off:off+n];pr=[]
        for k in range(0,n,4):
            word=struct.unpack_from('<I',raw,k)[0];expected=word
            if off+k in sp:p=sp[off+k];assert word==p['old_word'];expected=p['new_word'];pr.append(p)
            assert struct.unpack_from('<I',se,sg[1]+off+k)[0]==expected
        (HERE/f'setup_{a:08x}.original.bin').write_bytes(raw);focus.append(bs[a]);proof.append({'module':'SETUP','address':hex(a),'offset':hex(off),'bytes':n,'sha256':sha(raw),'relocations':pr})
    (HERE/'setup_lifecycle_focus.c').write_text('\n'.join(focus))
    driver=read('extracted/MODULES2/SNDDRV.IRX');lib=read('extracted/MODULES/LIBSD.IRX')
    imports=[]
    for a,ordinal,name in [(0x8ec0,4,'sceSdInit'),(0x8ec8,5,'sceSdSetParam'),(0x8ed0,6,'sceSdGetParam'),(0x8ed8,7,'sceSdSetSwitch'),(0x8ee0,9,'sceSdSetAddr')]:
        words=struct.unpack_from('<II',driver,160+a);assert words==(0x03e00008,0x24000000|ordinal);imports.append({'driver_address':hex(a),'library':'libsd','ordinal':ordinal,'resolved_name':name,'words':[hex(x)for x in words]})
    j={'status':'passed','inputs':files,'functions':proof,'total_original_words':sum(x['bytes']//4 for x in proof),'support_relocations':sum(len(x.get('relocations',[]))for x in proof if x['module']=='SUPPORT'),'setup_relocations':sum(len(x.get('relocations',[]))for x in proof if x['module']=='SETUP'),'imports':imports,'limits':['IRX relocation loader warnings at zero analysis base are recorded; every selected IOP instruction equals original file bytes. Body ranges may include switch-table bytes; checked_words records actual disassembly comparisons.','Ghidra inferred types/names and unaff_gp expressions are not original symbols.','The original IOP100Hz timer phase and thread/RPC interleaving are not measured by static analysis.','No original or Xbox code executed.']}
    (HERE/'source_evidence.json').write_text(json.dumps(j,indent=2)+'\n');print(json.dumps({k:j[k]for k in ['status','total_original_words','support_relocations']}))
if __name__=='__main__':main()
