"""Bounded static asset/code/framebuffer inspection; no image execution."""
from pathlib import Path
import hashlib,json,re,sys,struct
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parent
ROOT=PROJECT.parents[1]
sys.path.insert(0,str(ROOT/'tools'))
sys.path.insert(0,str(ROOT/'native_prototype/xbox_viewer'))
from inspect_xbe import inspect_bytes,source_definitions
from audit_collision import mapped_raw
from coff_reader import coff
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    build=json.loads((HERE/'build_report.json').read_text(encoding='utf-8'));assert build['status']=='linked'
    assert build['build_id'] in ('FRT9-20260913-B-XEMU','FRT9-20260913-B-DUAL')
    required={'nominal_timer','preparation_backend','preparation_platform','startup_adapter','startup_memory_view','startup_progress'}
    assert required<=build['translation_units'].keys()
    bgm_required={'battle_driver','battle_player','battle_reader','battle_platform'}
    assert bgm_required<=build['translation_units'].keys()
    assert {'network_index','network_platform','play_notice'}<=build['translation_units'].keys()
    assert 'storage' not in build['translation_units'] and 'startup_contract_exports' not in build['translation_units']
    assert build['sources_unchanged_during_build']
    assert sha(HERE/'main.map')==build['map_sha256']
    pe=(HERE/'main.exe').read_bytes();xbe=(HERE/'bin/default.xbe').read_bytes()
    assert sha(HERE/'main.exe')==build['pe']['sha256'] and sha(HERE/'bin/default.xbe')==build['xbe']['sha256']
    structure=inspect_bytes(xbe,source_definitions(ROOT/'vendor/nxdk'))
    (HERE/'xbe_structure.json').write_text(json.dumps(structure,indent=2)+'\n',encoding='utf-8')
    symbols={};map_records=[]
    for match in re.finditer(r'^\s*[0-9a-fA-F]{4}:[0-9a-fA-F]{8}\s+(\S+)\s+([0-9a-fA-F]{16})\s+(.+)$',(HERE/'main.map').read_text(encoding='utf-8'),re.M):
        name,address,owner=match.groups();record={'name':name,'address':int(address,16),'owner':owner.strip()}
        symbols[name]=record;map_records.append(record)
    assert structure['entry_address']==symbols['_WinMainCRTStartup']['address']
    assert symbols['_eqoa_test_observer']['owner']=='test_observer.obj'
    assert symbols['_eqoa_preparation_observer']['owner']=='test_observer.obj'
    assert symbols['_eqoa_network_observer']['owner']=='test_observer.obj'
    assert not structure['non_kernel_imports']
    audio_exports=('_XAudioInit','_XAudioProvideSamples','_XAudioPlay','_XAudioPause','_EqoaAudioOutputMask','_EqoaAudioFaulted','_ac97Device')
    for name in audio_exports:
        assert symbols[name]['owner']=='audio_hal_local.obj',(name,symbols[name]['owner'])
    assert not any('libnxdk_hal:audio.obj' in r['owner'] for r in map_records),'Old paired HAL object was linked'
    mapped=structure['sections']
    def xsection(address,size):
        selected=[s for s in mapped if s['virtual_address']<=address and address+size<=s['virtual_end']]
        assert len(selected)==1;return selected[0]
    def pe_bytes(address,size):
        rva=address-build['pe']['image_base']
        selected=[s for s in build['pe']['sections'] if s['rva']<=rva and rva+size<=s['rva']+s['raw_bytes']]
        assert len(selected)==1;section=selected[0];offset=section['raw_offset']+rva-section['rva']
        return pe[offset:offset+size]
    objects={name:coff(HERE/f'link_objects/{name}.obj') for name in build['objects']}
    # The pinned optimizing compiler emits mov eax, immediate; ret for this
    # constant export. Check the actually linked backend agrees with the fence.
    output_mask=build['enabled_audio_outputs']
    expected_mask_code=b'\xb8'+struct.pack('<I',output_mask)+b'\xc3'
    mask_address=symbols['_EqoaAudioOutputMask']['address']
    assert pe_bytes(mask_address,6)==expected_mask_code
    assert mapped_raw(xbe,mapped,mask_address,6)==expected_mask_code
    text=(PROJECT/'assets/assets.cpp').read_text(encoding='utf-8')
    arrays={name:bytes(int(value) for value in re.findall(r'\d+',body))
            for name,body in re.findall(r'static const std::uint8_t (\w+)\[\] = \{(.*?)\};',text,re.S)}
    assert arrays
    records=[('assets',name,expected) for name,expected in arrays.items()]
    audio_text=(PROJECT/'native/ui_audio_assets.hpp').read_text(encoding='utf-8')
    banks={name:bytes(int(value) for value in re.findall(r'\d+',body))
           for name,body in re.findall(r'static const uint8_t (\w+)\[\]\s*=\s*\{(.*?)\};',audio_text,re.S)}
    assert len(banks)==5
    records += [('ui_audio',name,expected) for name,expected in banks.items()]
    music_text=(PROJECT/'native/ui_music_data.hpp').read_text(encoding='utf-8')
    music_banks={name:bytes(int(value) for value in re.findall(r'\d+',body))
                 for name,body in re.findall(r'static const uint8_t (music_bank_\d+)\[\]\s*=\s*\{(.*?)\};',music_text,re.S)}
    assert len(music_banks)==9
    records += [('ui_music',name,expected) for name,expected in music_banks.items()]
    extra_text=(PROJECT/'native/startup_textures.cpp').read_text(encoding='utf-8')
    extra={name:bytes(int(value) for value in re.findall(r'\d+',body))
           for name,body in re.findall(r'static const std::uint8_t (\w+)\[\]\s*=\s*\{(.*?)\};',extra_text,re.S)}
    assert len(extra)==4
    records += [('startup_textures',name,expected) for name,expected in extra.items()]
    startup_text=(PROJECT/'native/startup_assets.cpp').read_text(encoding='utf-8')
    body=re.search(r'static const std::uint16_t text_data\[\]\s*=\s*\{(.*?)\};',startup_text,re.S).group(1)
    words=[int(v) for v in re.findall(r'\d+',body)]
    records.append(('startup_assets','text_data',struct.pack('<'+'H'*len(words),*words)))
    body=re.search(r'static const EulaLine line_data\[\]\s*=\s*\{(.*?)\};',startup_text,re.S).group(1)
    words=[int(v) for v in re.findall(r'\d+',body)]
    assert len(words)==416*2
    records.append(('startup_assets','line_data',struct.pack('<'+'I'*len(words),*words)))
    checks=[]
    for object_name,name,expected in records:
        asset_object=objects[object_name]
        candidates=[s for s in asset_object['symbols'].values() if s['name'].startswith('?'+name+'@') and s['section']>0]
        assert len(candidates)==1,name;sym=candidates[0];section=asset_object['sections'][sym['section']]
        assert section['body'][sym['value']:sym['value']+len(expected)]==expected,name
        address=symbols[sym['name']]['address']
        assert pe_bytes(address,len(expected))==expected,name
        assert mapped_raw(xbe,mapped,address,len(expected))==expected,name
        target=xsection(address,len(expected));assert not target['writable'] and not target['executable']
        checks.append({'name':name,'object':object_name,'bytes':len(expected),'sha256':hashlib.sha256(expected).hexdigest(),
                       'address':address,'xbe_section':target['name'],'coff_pe_xbe_exact':True})
    frame=[s for s in objects['main']['symbols'].values() if s['name'].startswith('?frame@') and s['section']>0]
    assert len(frame)==1;frame=frame[0];section=objects['main']['sections'][frame['section']]
    assert section['name']=='.bss' and section['raw']==0 and section['size']-frame['value']>=640*448*4
    address=symbols[frame['name']]['address'];target=xsection(address,640*448*4)
    assert target['writable'] and address>=target['virtual_address']+target['raw_size']
    framebuffer={'address':address,'bytes':640*448*4,'xbe_section':target['name'],'writable_zero_fill':True}
    observer_blocks=[]
    for name,size in (('_eqoa_test_observer',128),('_eqoa_preparation_observer',96),('_eqoa_battle_observer',208)):
        assert symbols[name]['owner'].endswith('test_observer.obj')
        address=symbols[name]['address'];target=xsection(address,size)
        assert target['writable'] and address>=target['virtual_address']+target['raw_size']
        observer_blocks.append({'name':name,'address':address,'bytes':size,'writable_zero_fill':True})
    text_checks=[];unmapped=[]
    for name,obj in objects.items():
        for index,section in obj['sections'].items():
            if section['name']!='.text' or not section['size']:continue
            # Static C names such as ISR/DPC can exist in several objects.
            # Resolve by owning object before deriving a section base address.
            owned={r['name']:r for r in map_records if r['owner'].endswith(name+'.obj')}
            candidates={owned[s['name']]['address']-s['value'] for s in obj['symbols'].values() if s['section']==index and s['name'] in owned}
            if not candidates:
                unmapped.append({'object':name,'section':index,'bytes':section['size']});continue
            assert len(candidates)==1,(name,index);address=next(iter(candidates));assert xsection(address,section['size'])['executable']
            mask=bytearray(b'\1'*section['size'])
            for fix in section['fixups']:mask[fix['offset']:fix['offset']+4]=bytes(4)
            actual=mapped_raw(xbe,mapped,address,section['size'])
            assert actual==pe_bytes(address,section['size']),(name,index)
            assert all(not mask[i] or section['body'][i]==actual[i] for i in range(section['size'])),(name,index)
            text_checks.append({'object':name,'section':index,'address':address,'bytes':section['size'],
                                'nonrelocated_bytes':sum(mask),'masked_relocation_words':len(section['fixups'])})
    report={'status':'passed','build_id':build['build_id'],'xbe':build['xbe'],'assets':checks,
            'audio_mode':build['audio_mode'],'linked_audio_output_mask':output_mask,'local_audio_hal_only':True,
            'observer_blocks':observer_blocks,'preparation_translation_units':sorted(required),
            'battle_translation_units':sorted(bgm_required),
            'asset_bytes':sum(c['bytes'] for c in checks),'framebuffer':framebuffer,
            'text_sections':text_checks,'text_bytes':sum(c['bytes'] for c in text_checks),
            'coff_sections_without_linked_map_symbol':unmapped,'mismatches':0,
            'target_executed':False,'emulator_executed':False,
            'limits':'Static authored asset arrays, linked code and image structure. COFF relocation words are masked; '
                     'PE and XBE code bytes match exactly. No USB, scanout, timing, audio or PS2 equivalence execution evidence.'}
    (HERE/'image_inspection.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':report['status'],'asset_arrays':len(checks),'asset_bytes':report['asset_bytes'],
                      'framebuffer':framebuffer,'text_sections':len(text_checks),'xbe':report['xbe']},indent=2))
if __name__=='__main__':main()
