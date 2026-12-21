"""Recheck geometry/material source against the original ELF, read-only inputs."""
import json,struct
from original import HERE,FONT_DIR,source
from test_geometry import ROOT,sha
def elf_offset(elf,va,size):
    off=struct.unpack_from('<I',elf,28)[0];stride,count=struct.unpack_from('<HH',elf,42)
    for i in range(count):
        kind,pos,address,_,length,*_=struct.unpack_from('<8I',elf,off+i*stride)
        if kind==1 and address<=va and va+size<=address+length:return pos+va-address
    raise ValueError(hex(va))
def main():
    elfpath=ROOT/'extracted/NTGUI2.ELF';elf=elfpath.read_bytes();assert sha(elfpath)=='c47d4740c52bdf6204d7c7ffdac7c54f2b68a0374d0932688cffabc6c01ac223'
    words,_=source();functions=[];count=0
    for address in(0x18b9b8,0x18b708,0x17f728,0x17f598,0x180e6c,0x108af0,0x17f084):
        path=FONT_DIR/'source'/f'{address:08x}.bin'
        raw=path.read_bytes();offset=elf_offset(elf,address,len(raw));assert elf[offset:offset+len(raw)]==raw
        functions.append(dict(address=hex(address),bytes=len(raw),original_offset=offset,sha256=sha(path)));count+=len(raw)//4
    factor_offset=elf_offset(elf,0x4f8a08,8);assert struct.unpack_from('<Q',elf,factor_offset)[0]==0x3fec28f5c28f5c28
    refs=ROOT/'native_prototype/frontend_iteration5/gs_source/references';manifest=json.loads((refs/'manifest.json').read_text());references=[]
    for name in('GSRegs.h','GSDrawScanline.cpp','GSVector4i.h'):
        row=next(r for r in manifest['files']if r['file']==name);assert sha(refs/name)==row['sha256'];references.append(row)
    report=dict(original_sha256=sha(elfpath),functions=functions,original_words_checked=count,geometry_words_disassembly_checked=len(words),mismatches=0,initial_scale_words=['0x3f2e147a','0x3f1eb851'],double_scale_factor=dict(address='0x4f8a08',bits='0x3fec28f5c28f5c28'),references=references,limits='Original source bytes pinned. GS reference decodes materials and describes filtering arithmetic; no rasterized output claim.')
    (HERE/'source_evidence.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(functions=len(functions),words=count,disassembly_words=len(words),mismatches=0)))
if __name__=='__main__':main()
