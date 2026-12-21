"""Record the original software-decoder words and binary64 coefficient table."""
from pathlib import Path
import hashlib,json,struct
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
def sha(data):return hashlib.sha256(data).hexdigest()
def main():
    path=ROOT/'module_research/recovered_AUT/SUPPORT.REL';data=path.read_bytes()
    table=data[0x1070d8:0x107128];assert len(table)==80
    coefficients=struct.unpack('<10d',table)
    spans={'AdpcmToPcm':(0x5a490,0x320),'dptoli':(0xdfae8,0x98),'VIWave_Create':(0xb95f8,0xb8),'VIWave_Format':(0xb96d8,8)}
    report={'source':str(path.relative_to(ROOT)),'source_sha256':sha(data),'table':{'rel_offset':'0x1070d8','bytes':80,'sha256':sha(table),
        'values':coefficients,'bits':[f'{word:016x}' for word in struct.unpack('<10Q',table)]},
        'code_spans':{name:{'rel_offset':hex(off),'bytes':size,'sha256':sha(data[off:off+size]),'words':[f'{w:08x}' for w in struct.unpack('<'+'I'*(size//4),data[off:off+size])]} for name,(off,size) in spans.items()},
        'scope':'Raw words/table snapshot for source review; not execution or an independent instruction-semantic oracle'}
    (HERE/'ui_adpcm_source.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report['table'],indent=2))
if __name__=='__main__':main()
