"""Bounded additional original UI tile; never writes sealed frontend assets."""
from pathlib import Path
import hashlib,json,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;M=HERE.parent;ROOT=M.parents[1]
OUT=HERE/'startup_textures';OUT.mkdir(exist_ok=True)
sys.path.insert(0,str(ROOT/'asset_research'))
from asset_archive import open_asset
from PIL import Image
def sha(b):return hashlib.sha256(b).hexdigest()
def array(name,data):
    return 'static const std::uint8_t '+name+'[] = {\n'+''.join('    '+','.join(str(x) for x in data[i:i+32])+',\n' for i in range(0,len(data),32))+'};\n'
sealed=ROOT/'native_prototype/frontend_runtime/assets'
sealed_before={p.name:sha(p.read_bytes()) for p in sealed.iterdir() if p.is_file()}
sprites=json.loads((ROOT/'native_prototype/frontend_runtime/asset_work/ui_sprite_table.json').read_text())
required_ids=[0x20,0x51,0x52,0x53,0x54]
records=[x for x in sprites['sprites'] if x['id'] in required_ids]
packed_hashes={x['hash'] for x in json.loads((sealed/'packed_assets.json').read_text())['textures']}
required_hashes={x['texture_hash'] for x in records}-packed_hashes
assert 0xba4eb540 in required_hashes and 0x4e78749a in required_hashes
found=[];arrays=[];rows=[]
with open_asset('/DATA2/UI.CSF') as (reader,roots,source):
    for node in (n for r in roots for n in r.walk() if n.kind==0x1000):
        payload=node.payload(reader)
        rid,w,h,fmt,mips,count=struct.unpack_from('<I5i',payload)
        if rid not in required_hashes:continue
        assert 0<w<=512 and 0<h<=512 and (fmt,mips)==(1,1) and 0<count<=256
        record=next(x for x in records if x['texture_hash']==rid)
        palette=payload[24:24+count*4];pos=24+count*4
        stride=struct.unpack_from('<i',payload,pos)[0];pos+=4
        assert w<=stride and pos+stride*h==len(payload)
        indices=b''.join(payload[pos+y*stride:pos+y*stride+w] for y in range(h))
        assert max(indices)<count
        rgba=b''.join(palette[i*4:i*4+4] for i in indices)
        found.append({'hash':rid,'name':record['resource_name'],'width':w,'height':h,'source_stride':stride,
                      'palette_count':count,'source_payload_offset':node.payload_offset,'source_payload_sha256':sha(payload),
                      'indices_sha256':sha(indices),'palette_sha256':sha(palette),'rgba_sha256':sha(rgba)})
        name='blue_tile' if rid==0xba4eb540 else f'texture_{rid:08x}'
        (OUT/f'{name}.i8').write_bytes(indices);(OUT/f'{name}.palette.rgba').write_bytes(palette)
        Image.frombytes('RGBA',(w,h),rgba).save(OUT/f'{name}.png')
        arrays.append(array(name+'_indices',indices)+array(name+'_palette',palette))
        rows.append('{0x%08xu,%d,%d,%d,%d,%s_indices,%s_palette}'%(rid,w,h,w,count,name,name))
assert {x['hash'] for x in found}==required_hashes
cpp='// Generated exact original texture bytes; see asset_work/startup_textures/manifest.json.\n#include "startup_textures.hpp"\nnamespace eqoa_frontend { namespace assets { namespace {\n'
cpp+=''.join(arrays)+'static const Texture startup[] = {\n'+',\n'.join(rows)+'\n};\n}\n'
cpp+='const Texture* startup_texture(std::uint32_t hash) { for(const auto& t:startup)if(t.hash==hash)return &t;return nullptr; }\n} }\n'
(M/'native/startup_textures.cpp').write_text(cpp)
(M/'native/startup_textures.hpp').write_text('''#ifndef EQOA_STARTUP_TEXTURES_HPP
#define EQOA_STARTUP_TEXTURES_HPP
#include "../../frontend_runtime/assets/assets.hpp"
namespace eqoa_frontend { namespace assets {
// Additional original source assets absent from the sealed earlier checkpoint.
const Texture* startup_texture(std::uint32_t hash);
} }
#endif
''')
assert sealed_before=={p.name:sha(p.read_bytes()) for p in sealed.iterdir() if p.is_file()}
manifest={'status':'PASS','source_archive':source,'original_ui_sprites':records,'textures':found,
          'generated':{str(p.relative_to(M)):sha(p.read_bytes()) for p in (M/'native/startup_textures.hpp',M/'native/startup_textures.cpp')},
          'preserved_sealed_files':sealed_before,
          'notes':['Exact original linear indices and palette RGBA bytes; no resampling or alpha transformation.',
                   'Additional texture accessor returns null for all other hashes. Existing UI ID32 table record remains unchanged.']}
(OUT/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'status':'PASS','textures':found,'generated':manifest['generated']},indent=2))
