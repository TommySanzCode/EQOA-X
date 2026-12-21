"""Prove the Xbox image selects the tested app primitives, not the slow SDK entries."""
from pathlib import Path
import hashlib,json,re,subprocess,sys
HERE=Path(__file__).resolve().parent;PROJECT=HERE.parent
sys.path.insert(0,str(PROJECT/'xbox'));from coff_reader import coff
out=HERE/'memory_target';out.mkdir(exist_ok=True)
build=json.loads((PROJECT/'xbox/build_report.json').read_text())
assert build['status']=='linked' and build['sources_unchanged_during_build']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(PROJECT/'xbox/bin/default.xbe')==build['xbe']['sha256']
obj=coff(PROJECT/'xbox/objects/fast_memory.obj')
mapping=(PROJECT/'xbox/main.map').read_text();records=[]
for name,opcodes in (('_memcpy',(b'\xf3\xa5',b'\xf3\xa4')),('_memset',(b'\xf3\xab',b'\xf3\xaa'))):
    found=re.findall(r'^\s*[0-9a-fA-F]{4}:[0-9a-fA-F]{8}\s+'+name+r'\s+([0-9a-fA-F]{16})\s+(.+)$',mapping,re.M)
    assert len(found)==1 and 'fast_memory.obj' in found[0][1],(name,found)
    symbol=next(s for s in obj['symbols'].values() if s['name']==name and s['section']>0)
    section=obj['sections'][symbol['section']]
    later=[s['value'] for s in obj['symbols'].values() if s['section']==symbol['section'] and s['value']>symbol['value']]
    end=min(later) if later else section['size'];code=section['body'][symbol['value']:end]
    assert all(opcode in code for opcode in opcodes),name
    assert not section['fixups'],'No library call or recursive primitive relocation is expected'
    address=int(found[0][0],16)
    r=subprocess.run(['C:/msys64/mingw64/bin/llvm-objdump.exe','-d',f'--start-address={address}',f'--stop-address={address+len(code)}',str(PROJECT/'xbox/main.exe')],capture_output=True,text=True,check=True)
    assert not re.search(r'\b(call|calll|std|fld|fst|xmm\d)\b',r.stdout),r.stdout
    (out/(name+'.txt')).write_text(r.stdout)
    records.append({'symbol':name,'address':address,'owner':found[0][1].strip(),'bytes':len(code),'rep_dword_and_byte_tail':True,'external_relocations':0})
old=PROJECT.parent/'frontend_iteration3/xbox';oldmap=(old/'main.map').read_text()
for name in ('_memcpy','_memset'):
    match=re.search(r'^\s*[0-9a-fA-F]{4}:[0-9a-fA-F]{8}\s+'+name+r'\s+([0-9a-fA-F]{16})\s+(.+)$',oldmap,re.M)
    assert match and 'libpdclib' in match[2];address=int(match[1],16)
    r=subprocess.run(['C:/msys64/mingw64/bin/llvm-objdump.exe','-d',f'--start-address={address}',f'--stop-address={address+80}',str(old/'main.exe')],capture_output=True,text=True,check=True)
    (out/('FRT3'+name+'.txt')).write_text(r.stdout)
report={'status':'passed','build_id':build['build_id'],'xbe':build['xbe'],'machine':'I386','functions':records,
        'source_sha256':sha(PROJECT/'xbox/fast_memory.c'),'object_sha256':obj['sha256'],'target_executed':False}
(out/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
