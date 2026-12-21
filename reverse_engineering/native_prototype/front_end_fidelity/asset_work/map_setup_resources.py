"""Map observed SETUP strings to original CSF IDs using source VIHashResourceID."""
from pathlib import Path
import collections,hashlib,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/'asset_research'))
from asset_archive import open_asset
def sha(d):return hashlib.sha256(d).hexdigest()
def resource_id(name):
    # Source VIHashResourceID0x808538: signed char promoted then hash*0x83+c.
    h=0
    for c in name.encode('ascii'):h=(h*131+c)&0xffffffff
    return h
setup_path=ROOT/'module_research/recovered_AUT/SETUP.REL'
strings=json.loads((ROOT/'native_prototype/main_menu/source_work/SETUP.strings.json').read_text())
observed=[s for s in strings if s['text'].lower().endswith(('.tga','.csf')) or 'splash' in s['text'].lower() or 'island' in s['text'].lower()]
surfaces=[];other=[]
with open_asset('/DATA2/SETUP.CSF') as (reader,roots,source):
    for n in (n for r in roots for n in r.walk()):
        if n.kind!=0x1000:
            other.append({'kind':hex(n.kind),'version':n.version,'offset':n.offset,'payload_offset':n.payload_offset,'payload_size':n.payload_size,
                          'payload_prefix_hex':reader.read(n.payload_offset,min(64,n.payload_size)).hex()});continue
        data=n.payload(reader);rid,w,h,fmt,mips,pc=struct.unpack_from('<I5i',data);assert fmt==1 and mips==1 and 0<pc<=256
        palette=[list(data[p:p+4]) for p in range(24,24+4*pc,4)]
        pos=24+4*pc;stride=struct.unpack_from('<i',data,pos)[0];pos+=4
        assert w<=stride<=2048 and pos+h*stride==len(data)
        pixels=b''.join(data[pos+y*stride:pos+y*stride+w] for y in range(h))
        assert max(pixels)<pc
        rgba=b''.join(bytes(palette[i]) for i in pixels)
        matches=[s for s in observed if resource_id(s['text'])==rid]
        surfaces.append({'resource_hex':f'{rid:08x}','width':w,'height':h,'source_stride':stride,'source_format':fmt,
                         'object_offset':n.offset,'palette_rgba':palette,'palette_alpha_values':sorted({p[3] for p in palette}),
                         'used_alpha_counts':dict(sorted(collections.Counter(palette[i][3] for i in pixels).items())),
                         'payload_sha256':sha(data),'indices_sha256':sha(pixels),'expanded_source_rgba_sha256':sha(rgba),
                         'observed_name_matches':matches})
    archive_source=source
support=(ROOT/'module_research/recovered_AUT/SUPPORT.REL').read_bytes()
hashwords=struct.unpack_from('<16I',support,0x8538)
result={'hash_function':{'analysis_va':'0x00808538','rel_offset':'0x8538','length':64,'original_words':[f'{w:08x}' for w in hashwords],
                         'sha256':sha(support[0x8538:0x8578]),'ascii_formula':'h=0; for each non-NUL ASCII byte c: h=(h*131+c)&0xffffffff',
                         'basis':'Recovered SUPPORT decompilation and pinned original 16 MIPS words; ASCII-only names here avoid signed-char ambiguity.'},
        'setup_rel':{'path':str(setup_path),'sha256':sha(setup_path.read_bytes())},'archive':archive_source,
        'surfaces':surfaces,'other_objects':other,
        'observed_strings_and_hashes':[dict(s,resource_hex=f'{resource_id(s["text"]):08x}') for s in observed]}
(HERE/'setup_resource_map.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'surfaces':[{k:s[k] for k in ('resource_hex','width','height','palette_alpha_values','observed_name_matches')} for s in surfaces],
                  'other_objects':other,'hash_words':result['hash_function']['original_words']},indent=2))
