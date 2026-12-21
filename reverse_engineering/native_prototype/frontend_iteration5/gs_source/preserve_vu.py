from pathlib import Path
import hashlib,json,re,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
raw=(ROOT/'module_research/recovered_AUT/SUPPORT.REL').read_bytes()
vu=(ROOT/'vu_research/raster_vu_microcode.bin').read_bytes()
assert hashlib.sha256(vu).hexdigest()=='12dbe7e6511a998a93824afdf12a0baec40eb4cb0fa1f08de110d5559e1b270e'
mapping=json.loads((ROOT/'vu_research/upload_map.json').read_text())
for block in mapping['upload']['blocks']:
    assert vu[int(block['vu_byte_start'],16):int(block['vu_byte_end_exclusive'],16)]==raw[int(block['source_start'],16):int(block['source_end_exclusive'],16)]
selected=[(0,0x19),(0x1a,0x9e),(0x40d,0x43c),(0x5ab,0x608)]
lines=(ROOT/'vu_research/raster_disassembly.txt').read_text().splitlines();out=[]
for line in lines:
    m=re.match(r'^([0-9A-F]{3}) \|',line)
    if m and any(a<=int(m[1],16)<=b for a,b in selected):out.append(line)
(HERE/'ui_vu_pairs.txt').write_text('\n'.join(out)+'\n')
(HERE/'raster_vu_microcode.bin').write_bytes(vu)
# Original upper/lower words essential to the RGBA path, independently read
# directly from the MPG data rather than trusting the old listing text.
expected={0x5b8:(0x81fa3b7c,0x000002ff),0x5c5:(0x8000033c,0x01faaf2a),
          0x5c9:(0x01f45801,0x01f7e17c),0x5cd:(0x81e9bb7d,0x019481bc),
          0x5e3:(0x8000033c,0x01faaf2a),0x5e7:(0x01f45801,0x01f7e17c)}
for address,pair in expected.items():assert struct.unpack_from('<II',vu,address*8)==pair
(HERE/'vu_proof.json').write_text(json.dumps({'source':'SUPPORT.REL exact MPG blocks','all_2029_pairs_match_original':True,'vu_sha256':hashlib.sha256(vu).hexdigest(),'selected_ranges_inclusive':selected,'critical_lower_upper_words':{hex(k):[hex(w) for w in v] for k,v in expected.items()},'semantics':'Static dataflow, paired instruction scheduling considered; no hardware execution or complete VU precision claim'},indent=2)+'\n')
sys.path.insert(0,str(ROOT/'native_prototype/front_end_fidelity/asset_work/runtime'))
from capstone import Cs,CS_ARCH_MIPS,CS_MODE_MIPS64,CS_MODE_LITTLE_ENDIAN
cs=Cs(CS_ARCH_MIPS,CS_MODE_MIPS64|CS_MODE_LITTLE_ENDIAN)
for address in (0x819238,0x824cb0,0x825378,0x830c48,0x81f078,0x81c6d0):
    body=(HERE/f'{address:08x}.mips.bin').read_bytes();result=[]
    for i in range(0,len(body),4):
        word=struct.unpack_from('<I',body,i)[0];ins=list(cs.disasm(body[i:i+4],address+i))
        label=(ins[0].mnemonic+' '+ins[0].op_str) if ins else 'unmapped R5900 word'
        if word>>26 in (30,31):label=f'R5900 {"lq" if word>>26==30 else "sq"} gpr{word>>16&31},0x{word&65535:04x}(gpr{word>>21&31})'
        result.append(f'{address+i:08x} {word:08x} {label}')
    (HERE/f'{address:08x}.words.txt').write_text('\n'.join(result)+'\n')
print('2029 original VU pairs matched; six critical pairs checked; six CPU listings preserved.')
