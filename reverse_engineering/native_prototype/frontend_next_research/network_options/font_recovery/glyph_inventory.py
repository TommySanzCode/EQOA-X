"""Export only original English glyph indices/metrics/palette for a later adapter."""
import json,struct
from extract_assets import HERE,ROOT,sha,save,elf_offset
from font_model import Font
def main():
    original=(HERE/'assets/JAPANESE.PF').read_bytes();assert sha(original)=='34f247da307de6cd84d38b7140d798bad973f6de36c2c93a177f3c8ca15ccb8e'
    font=Font(original);glyphs=[];pixels=bytearray()
    for code in range(32,127):
        g=font.lookup(code);assert g and g.face==0x70
        offset=len(pixels);pixels+=font.pixels4(g)
        glyphs.append(dict(code=code,character=chr(code),face=g.face,index=g.index,original_bitmap_offset=g.bitmap,original_stride=g.stride,
            original_metrics_offset=g.metrics_offset,metrics=list(g.metrics),width=g.width,height=g.height,indices_offset=offset))
    out=HERE/'decoded';out.mkdir(exist_ok=True);save(out/'english.indices.bin',pixels)
    elf=(ROOT/'extracted/NTGUI2.ELF').read_bytes();assert sha(elf)=='c47d4740c52bdf6204d7c7ffdac7c54f2b68a0374d0932688cffabc6c01ac223'
    static=[]
    for address,size in[(0x4f8a08,8),(0x4f8e50,32),(0x4fc700,16)]:
        pos=elf_offset(elf,address,size);raw=elf[pos:pos+size];save(out/(f'{address:08x}.static.bin'),raw);static.append(dict(address=address,offset=pos,bytes=raw.hex(),sha256=sha(raw)))
    rows=[]
    for label in('Network Settings','Add Setting','Edit Setting','Delete Setting','Test Connection '):
        rows.append(dict(text=label,unicode_codes=[ord(c)for c in label],unscaled_advance_metric_sum=sum(font.lookup(ord(c)).metrics[6]for c in label)))
    report=dict(font='JAPANESE.PF',original_sha256=sha(original),decoded_index_sha256=sha(pixels),palette_rgba_ps2=font.palette4(0x70),glyphs=glyphs,labels=rows,
        static_source=static,title_scalar_operand_binary64=struct.unpack('<d',bytes.fromhex(static[0]['bytes']))[0],
        limits='Raw original glyph indices and signed metrics only. Metric sums are not measured widget pixel widths; transformed11-vertex rendering, filtering and live color/animation remain external.')
    save(out/'english.json',(json.dumps(report,indent=2,ensure_ascii=False)+'\n').encode());print(json.dumps(dict(glyphs=len(glyphs),index_bytes=len(pixels),labels=rows)))
if __name__=='__main__':main()
