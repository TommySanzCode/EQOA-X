"""Preserve raster source used for this new runtime; prior checkpoints read-only."""
import hashlib,json,re,struct
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
FUNCTIONS={
  0x818560:'material_init',0x819238:'material_text_pass',
  0x819680:'material_solid_pass',0x818de8:'material_mag_filter',
  0x81ca80:'viewport',0x81cbb0:'blit_full',
  0x81d2c8:'blit_rectangle',0x820c48:'draw_string16',
  0x804700:'timer_init',0x8047c0:'timer_handler',0x8047f8:'timer_get_time',
  0x8c1618:'ui_blit_ex',0x8c1728:'ui_blit_scaled',
  0x8c4c00:'window_init',0x8c4cd0:'window_init_copy',
  0x8c4d90:'row_center',0x8c4ed0:'window_resize',0x8c4f38:'window_draw',
  0x8c5770:'text_box',0x8c5f20:'draw_frame',0x8c6360:'horizontal_scroll',
  0x8c6a40:'tick_right',0x8c6c68:'tick_pulse',0x8c7040:'rich_text',
  0x8c79f0:'window_colors',0x8c3f58:'centered_string',0x8c4078:'centered_string2',0x8c4198:'centered_string3',
  0x8c5658:'window_text'
}
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
    out=HERE/'raster_source';out.mkdir(parents=True,exist_ok=True)
    elf=(ROOT/'game_modules/CLIENT.analysis.elf').read_bytes()
    shoff=struct.unpack_from('<I',elf,32)[0];ss,sn=struct.unpack_from('<HH',elf,46)
    sections=[struct.unpack_from('<10I',elf,shoff+i*ss) for i in range(sn)]
    def va(a,n):
        for s in sections:
            if s[1]!=8 and s[3]<=a and a+n<=s[3]+s[5]:return elf[s[4]+a-s[3]:s[4]+a-s[3]+n]
        raise ValueError(hex(a))
    src=(ROOT/'decompiled/client_engine/decompiled.c').read_text(encoding='utf-8')
    heads=list(re.finditer(r'/\* ===== ([0-9a-f]{8}) (.*?) ===== \*/',src))
    bodies={int(m[1],16):src[m.start():heads[i+1].start() if i+1<len(heads) else len(src)] for i,m in enumerate(heads) if int(m[1],16) in FUNCTIONS}
    sizes={int(c[0],16):int(c[2]) for l in (ROOT/'decompiled/client_engine/functions.tsv').read_text().splitlines()[1:] if len(c:=l.split('\t'))>2 and re.fullmatch('[0-9a-fA-F]{8}',c[0])}
    records=[]
    for addr,name in FUNCTIONS.items():
        if name=='placeholder':continue
        b=bodies[addr].encode();raw=va(addr,sizes[addr])
        p=out/f'{addr:08x}_{name}.c';p.write_bytes(b)
        p.with_suffix('.mips.bin').write_bytes(raw)
        records.append({'address':hex(addr),'name':name,'bytes':len(raw),'code_sha256':sha(raw),'pseudocode_sha256':sha(b)})
    (out/'source.json').write_text(json.dumps({'analysis_elf_sha256':sha(elf),'functions':records,'execution':False},indent=2)+'\n')
    print(json.dumps({'functions':len(records),'source_bytes':sum(r['bytes'] for r in records)}))
if __name__=='__main__':main()
