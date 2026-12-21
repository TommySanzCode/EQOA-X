"""Recover original disc fallback EULA and its original fixed-width line spans.

Original files and previous milestones are read-only. No original code executes.
"""
from pathlib import Path
import csv, hashlib, json, re, struct
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=HERE.parents[2]
SOURCE=ROOT/'native_prototype/front_end_fidelity/source_work'
WORD_IDS=[0x311,0x312,0x638,0x639,0x63a,0x63b,0x63c,0x70a,0x70b]

def sha(b):return hashlib.sha256(b).hexdigest()
def c_array(name,values,ctype):
    return 'static const '+ctype+' '+name+'[]={\n'+''.join('    '+','.join(str(x) for x in values[n:n+24])+',\n'for n in range(0,len(values),24))+'};\n'

def source_proof():
    paths=['module_research/recovered_AUT/SETUP.REL',
           'native_prototype/front_end_fidelity/source_work/SETUP.analysis.elf',
           'native_prototype/front_end_fidelity/source_work/SETUP.analysis.patches.json',
           'native_prototype/front_end_fidelity/source_work/decompiled_callbacks/decompiled.c',
           'native_prototype/front_end_fidelity/source_work/decompiled_callbacks/functions.tsv']
    files={p:sha((ROOT/p).read_bytes())for p in paths}
    raw=(ROOT/paths[0]).read_bytes();elf=(ROOT/paths[1]).read_bytes()
    patches={p['source_offset']:p for p in json.loads((ROOT/paths[2]).read_text())if p['module']=='SETUP'}
    ph=struct.unpack_from('<I',elf,28)[0];sz,n=struct.unpack_from('<HH',elf,42)
    segment=next(s for s in [struct.unpack_from('<8I',elf,ph+i*sz)for i in range(n)]if s[0]==1 and s[2]==0x400000)
    sizes={int(x['address'],16):int(x['body_bytes'])for x in csv.DictReader((ROOT/paths[4]).open(),delimiter='\t')}
    text=(ROOT/paths[3]).read_text();markers=list(re.finditer(r'/\* ===== ([0-9a-f]{8}) (.*?) ===== \*/',text))
    blocks={int(m[1],16):text[m.start():markers[i+1].start()if i+1<len(markers)else len(text)]for i,m in enumerate(markers)}
    records=[];focus=[]
    for va in [0x40bc68,0x40bd10,0x40c028,0x40c060,0x40c368,0x40c6c0,0x40c790,0x40ca68,0x40cac0,0x40eb88,0x40ef48,0x40f100,0x40f1f0]:
        off=va-0x400000;nb=sizes[va];b=raw[off:off+nb];applied=[]
        for k in range(0,nb,4):
            w=struct.unpack_from('<I',b,k)[0];expected=w
            if off+k in patches:
                p=patches[off+k];assert p['old_word']==w;expected=p['new_word'];applied.append(p)
            assert struct.unpack_from('<I',elf,segment[1]+off+k)[0]==expected,(hex(va+k),'source mismatch')
        (HERE/f'{va:08x}.original.bin').write_bytes(b)
        records.append({'address':hex(va),'original_offset':off,'bytes':nb,'sha256':sha(b),'relocations':applied})
        focus.append(blocks[va])
    (HERE/'eula_focus.c').write_text('\n'.join(focus))
    keyup=raw[0xc360:0xc368];assert struct.unpack('<II',keyup)==(0x03e00008,0xac80263c)
    assert elf[segment[1]+0xc360:segment[1]+0xc368]==keyup
    (HERE/'0040c360.original.bin').write_bytes(keyup)
    table=[]
    for k in range(0,0x38,4):
        off=0x82fd8+k;original=struct.unpack_from('<I',raw,off)[0];expected=original
        if off in patches:assert patches[off]['old_word']==original;expected=patches[off]['new_word']
        assert struct.unpack_from('<I',elf,segment[1]+off)[0]==expected
        table.append({'offset':k,'original_word':hex(original),'relocated_word':hex(expected)})
    return {'inputs':files,'functions':records,'original_words':sum(r['bytes']//4 for r in records),
            'relocation_words':sum(len(r['relocations'])for r in records),
            'eula_vtable':table,'keyup':{'address':'0x40c360','original_words':['0x03e00008','0xac80263c'],
                'sha256':sha(keyup),'effect':'jr ra; sw zero,0x263c(a0) in delay slot. Every delivered key-up clears repeat.'}}

def main():
    proof=source_proof()
    inventory=json.loads((ROOT/'iso_inventory.json').read_text(encoding='utf-8-sig'))
    entry=next(e for e in inventory['entries']if e['path']=='/DATA/EULA.TXT')
    assert entry['extent']*2048==entry['offset'] and entry['size']==19772
    with Path(inventory['source']).open('rb')as stream:
        stream.seek(entry['offset']);raw=stream.read(entry['size'])
    assert len(raw)==entry['size'] and raw[:32].hex()==entry['magic_hex'] and 0 not in raw
    (HERE/'EULA.original.txt').write_bytes(raw)
    widened=[32 if b==9 else b for b in raw]
    font_path=ROOT/'native_prototype/frontend_runtime/assets/packed_assets.json'
    font=json.loads(font_path.read_text())['font'];advance={g['codepoint']:g['advance']for g in font['glyphs']}
    assert all(c in advance for c in widened if c not in (10,13))
    # Original FUN40c790: mutate CR to space, test the prefix BEFORE the
    # current character, and retain trailing space/newline in each line span.
    i=0;start=0;last_space=0;lines=[];no_space_wraps=0
    while i<len(widened):
        if widened[i]==13:widened[i]=32
        ch=widened[i]
        if ch==10:
            lines.append({'offset':start,'length':i+1-start,'reason':'LF'})
            i+=1;start=i;last_space=0;continue
        if ch==32:last_space=i
        width=sum(advance[x]for x in widened[start:i])
        if width>500:
            if last_space==0:
                lines.append({'offset':start,'length':i-start,'reason':'no-space'})
                i-=1;start=i;no_space_wraps+=1
            else:
                lines.append({'offset':start,'length':last_space+1-start,'reason':'space'})
                i=last_space+1;start=i
            last_space=0
        else:i+=1
    if i!=start:lines.append({'offset':start,'length':i-start,'reason':'EOF'})
    assert no_space_wraps==0 # Original fallback text stays within this safe case.
    assert len(lines)>17 and len(lines)<=1024 and max(x['length']for x in lines)<256
    assert lines[0]['offset']==0 and lines[-1]['offset']+lines[-1]['length']==len(widened)
    assert all(a['offset']+a['length']==b['offset']for a,b in zip(lines,lines[1:]))
    text16=struct.pack('<'+'H'*(len(widened)+1),*widened,0)
    (HERE/'EULA.display.utf16le').write_bytes(text16)
    (HERE/'EULA.display.txt').write_text(''.join(chr(c)for c in widened),encoding='utf-8',newline='')
    line_bytes=b''.join(struct.pack('<II',x['offset'],x['length'])for x in lines)
    (HERE/'eula_lines.bin').write_bytes(line_bytes)
    words_path=ROOT/'native_prototype/front_end_fidelity/asset_work/WORDS.original.txt'
    words_data=words_path.read_bytes();words_lines=words_data.decode('utf-8-sig').splitlines()
    words={i:words_lines[i-1]for i in WORD_IDS}
    assert all(all(ord(c)<128 for c in s)for s in words.values())
    header='''// Generated from original disc text and word table; see startup_assets/eula_assets.json.
#pragma once
#include <cstdint>
#include <cstddef>
namespace eqoa_frontend { namespace startup_assets {
struct EulaLine {std::uint32_t offset,length;};
const std::uint16_t* eula_text();
std::size_t eula_text_length();
const EulaLine* eula_line(std::size_t index);
std::size_t eula_line_count();
const char* word(std::uint32_t original_id);
}}
'''
    native=BASE/'native';(native/'startup_assets.hpp').write_text(header)
    body='#include "startup_assets.hpp"\nnamespace eqoa_frontend { namespace startup_assets {\n'
    body+=c_array('text_data',widened+[0],'std::uint16_t')
    body+='static const EulaLine line_data[]={\n'+''.join('    {'+str(x['offset'])+','+str(x['length'])+'},\n'for x in lines)+'};\n'
    body+='const std::uint16_t* eula_text(){return text_data;}\nstd::size_t eula_text_length(){return sizeof(text_data)/sizeof(text_data[0])-1;}\n'
    body+='const EulaLine* eula_line(std::size_t i){return i<eula_line_count()?&line_data[i]:0;}\nstd::size_t eula_line_count(){return sizeof(line_data)/sizeof(line_data[0]);}\n'
    body+='const char* word(std::uint32_t id){switch(id){\n'+''.join('case '+str(i)+':return '+json.dumps(s)+';\n'for i,s in words.items())+'default:return 0;}}\n}}\n'
    (native/'startup_assets.cpp').write_text(body)
    result={'status':'passed','original_eula':entry,'original_sha256':sha(raw),'original_byte_counts':{'CR':raw.count(13),'LF':raw.count(10),'TAB':raw.count(9),'non_ascii':sum(c>=128 for c in raw)},
            'source_proof':proof,'font_source':str(font_path.relative_to(ROOT)),'font_manifest_sha256':sha(font_path.read_bytes()),'font_height':font['height'],
            'word_table_sha256':sha(words_data),'words':[{'id':i,'hex':hex(i),'text':s}for i,s in words.items()],
            'source_window_width':600,'line_width_threshold':500,'visible_rows':16,'maximum_scroll':len(lines)-17,'line_count':len(lines),'no_space_wraps':no_space_wraps,
            'text_utf16le_sha256':sha(text16),'line_spans_sha256':sha(line_bytes),'lines':lines,
            'generated':{str(p.relative_to(BASE)):sha(p.read_bytes())for p in [native/'startup_assets.hpp',native/'startup_assets.cpp']},
            'limits':['This is the original disc fallback, not a fabricated result for a memory-card/WAD lookup.','English data only; original language and memory-card precedence remain runtime responsibilities.','No original or Xbox code executed.']}
    (HERE/'eula_assets.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:result[k]for k in ['status','original_sha256','line_count','maximum_scroll','generated']}))
if __name__=='__main__':main()
