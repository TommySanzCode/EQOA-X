"""Preserve relevant existing SUPPORT pseudocode and relocated MIPS bytes read-only."""
import hashlib,json,re,struct
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
ADDRESSES={0x81ca80:'viewport',0x81cbb0:'blit_full',0x81d2c8:'blit_rectangle',0x820a28:'draw_string_8',0x820c48:'draw_string_16',0x8be638:'font_draw_string',0x8c12c0:'ui_blit_rectangle',0x8c1378:'ui_blit_full',0x8c3c08:'ui_draw_string_ex'}
ADDRESSES.update({0x821150:'raster_draw_centered_string_16',0x8be798:'font_draw_centered_string_16',0x8c4078:'ui_draw_centered_string_16',0x8c4b48:'get_ui_texture',0x8c4c00:'window_init',0x8c4d90:'row_center',0x8c5770:'text_box',0x8c6c68:'tick_pulse',0x8c6da8:'window_open',0x8c6f30:'text_width',0x8c7040:'draw_text_internal'})
ADDRESSES.update({0x804700:'timer_init',0x8047c0:'timer_handler',0x8047f8:'timer_get_time'})
ADDRESSES.update({0x131ee8:'boot_srand',0x131ef8:'boot_rand'})
def sha(data):return hashlib.sha256(data).hexdigest()
def main():
    out=HERE/'support_work';out.mkdir(exist_ok=True)
    ep=ROOT/'game_modules/CLIENT.analysis.elf';elf=ep.read_bytes();assert elf[:6]==b'\x7fELF\x01\x01'
    shoff=struct.unpack_from('<I',elf,32)[0];shsize,shnum=struct.unpack_from('<HH',elf,46)
    sections=[struct.unpack_from('<10I',elf,shoff+i*shsize) for i in range(shnum)]
    def readva(va,n):
        for s in sections:
            if s[1]!=8 and s[3]<=va and va+n<=s[3]+s[5]:
                off=s[4]+va-s[3];assert off+n<=len(elf);return elf[off:off+n]
        raise ValueError(hex(va))
    cp=ROOT/'decompiled/client_engine/decompiled.c';source=cp.read_text(encoding='utf-8')
    headers=list(re.finditer(r'/\* ===== ([0-9a-f]{8}) (.*?) ===== \*/',source));blocks={}
    for i,m in enumerate(headers):
        addr=int(m[1],16)
        if addr in ADDRESSES:blocks[addr]=source[m.start():headers[i+1].start() if i+1<len(headers) else len(source)]
    sizes={}
    for line in (ROOT/'decompiled/client_engine/functions.tsv').read_text().splitlines()[1:]:
        cols=line.split('\t')
        if len(cols)>2 and re.fullmatch('[0-9a-fA-F]{8}',cols[0]):sizes[int(cols[0],16)]=int(cols[2])
    funcs=[]
    for addr,name in ADDRESSES.items():
        body=blocks[addr];p=out/f'{addr:08x}_{name}.c';p.write_text(body,encoding='utf-8')
        raw=readva(addr,sizes[addr]);bp=p.with_suffix('.relocated_mips.bin');bp.write_bytes(raw)
        funcs.append({'address':f'0x{addr:08x}','name':name,'bytes':len(raw),'pseudocode':str(p.relative_to(HERE)),'pseudocode_sha256':sha(p.read_bytes()),'relocated_mips':str(bp.relative_to(HERE)),'relocated_mips_sha256':sha(raw)})
    literal=readva(0x9093b8,64).split(b'\0',1)[0].decode('ascii')
    icons=[]
    for tid in [0x58,0x59]:
        addr=0x909df8+tid*36;raw=readva(addr,36);w=struct.unpack('<9I',raw)
        icons.append({'texture_id':tid,'record_address':hex(addr),'words':list(w),'string_id':w[1],'uv':list(w[2:4]),'size':list(w[4:6]),'blend_enum':w[6],'alpha_float':struct.unpack('<f',raw[28:32])[0],'flags':w[8],'record_sha256':sha(raw)})
    report={'inputs':{'elf':{'path':str(ep.relative_to(ROOT)),'sha256':sha(elf)},'pseudocode':{'path':str(cp.relative_to(ROOT)),'sha256':sha(cp.read_bytes())}},'functions':funcs,'font_resource_name_at_0x9093b8':literal,'selected_menu_arrow_records':icons,'note':'Relocated static-analysis bytes are preserved with their original analysis ELF hash. No original instructions executed; no complete raster equivalence claimed.'}
    (out/'support_ui_evidence.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({'functions':len(funcs),'font_resource_name':literal,'source_bytes':sum(f['bytes'] for f in funcs),'arrows':icons},indent=2))
if __name__=='__main__':main()
