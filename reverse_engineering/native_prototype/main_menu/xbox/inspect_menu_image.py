"""Bounded static COFF/PE/XBE content inspection of the new menu only."""
from pathlib import Path
import hashlib,json,re,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
MENU=HERE.parent
ROOT=MENU.parents[1]
sys.path.insert(0,str(ROOT/'tools'))
sys.path.insert(0,str(ROOT/'native_prototype/xbox_viewer'))
from inspect_xbe import inspect_bytes,source_definitions
from audit_collision import coff,mapped_raw
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    build=json.loads((HERE/'build_report.json').read_text(encoding='utf-8'))
    assert build['status']=='linked'
    pe=(HERE/'main.exe').read_bytes();xbe=(HERE/'bin/default.xbe').read_bytes()
    assert sha(HERE/'main.exe')==build['pe']['sha256']
    assert sha(HERE/'bin/default.xbe')==build['xbe']['sha256']
    structure=inspect_bytes(xbe,source_definitions(ROOT/'vendor/nxdk'))
    (HERE/'xbe_structure.json').write_text(json.dumps(structure,indent=2)+'\n',encoding='utf-8')
    mapped=structure['sections'];symbols={}
    for match in re.finditer(r'^\s*[0-9a-fA-F]{4}:[0-9a-fA-F]{8}\s+(\S+)\s+([0-9a-fA-F]{16})\s+(.+)$',(HERE/'main.map').read_text(encoding='utf-8'),re.M):
        name,address,owner=match.groups();symbols[name]={'address':int(address,16),'owner':owner.strip()}
    assert structure['entry_address']==symbols['_WinMainCRTStartup']['address']
    assert not structure['non_kernel_imports']
    def xsection(address,size):
        selected=[s for s in mapped if s['virtual_address']<=address and address+size<=s['virtual_end']]
        assert len(selected)==1;return selected[0]
    def pe_bytes(address,size):
        rva=address-build['pe']['image_base']
        selected=[s for s in build['pe']['sections'] if s['rva']<=rva and rva+size<=s['rva']+s['raw_bytes']]
        assert len(selected)==1;section=selected[0];offset=section['raw_offset']+rva-section['rva']
        return pe[offset:offset+size]
    objects={name:coff(HERE/f'objects/{name}.obj') for name in ('main','menu_render')}
    header=(MENU/'assets/menu_assets.hpp').read_text(encoding='ascii');arrays={}
    for ty,name,body in re.findall(r'static const (uint8_t|uint32_t) (\w+)\[\] = \{(.*?)\};',header,re.S):
        values=[int(value) for value in re.findall(r'\d+',body)]
        arrays[name]=bytes(values) if ty=='uint8_t' else struct.pack('<'+'I'*len(values),*values)
    body=re.search(r'static const Glyph glyphs\[\] = \{(.*?)\};',header,re.S).group(1)
    values=[int(value) for value in re.findall(r'\d+',body)]
    arrays['glyphs']=struct.pack('<'+'H'*len(values),*values)
    assert set(arrays)=={'title_left','title_right','menu_left','menu_right','title_left_palette','title_right_palette','menu_left_palette','menu_right_palette','font_pixels','glyphs'}
    asset_checks=[];obj=objects['menu_render']
    for name,expected in arrays.items():
        matches=[s for s in obj['symbols'].values() if s['name'].startswith('?'+name+'@eqoa_menu_assets@@') and s['section']>0]
        assert len(matches)==1,name;sym=matches[0];section=obj['sections'][sym['section']]
        assert section['body'][sym['value']:sym['value']+len(expected)]==expected,name
        address=symbols[sym['name']]['address']
        assert pe_bytes(address,len(expected))==expected,name
        assert mapped_raw(xbe,mapped,address,len(expected))==expected,name
        target_section=xsection(address,len(expected));assert not target_section['writable'] and not target_section['executable']
        if name in ('title_left','title_right','menu_left','menu_right'):assert len(expected)==512*512
        asset_checks.append({'name':name,'bytes':len(expected),'sha256':hashlib.sha256(expected).hexdigest(),
            'address':address,'xbe_section':target_section['name'],'coff_pe_xbe_exact':True})
    frame=[s for s in objects['main']['symbols'].values() if s['name'].startswith('?frame@') and s['section']>0]
    assert len(frame)==1;frame=frame[0];section=objects['main']['sections'][frame['section']]
    assert section['name']=='.bss' and section['raw']==0 and section['size']-frame['value']==640*480*4
    address=symbols[frame['name']]['address'];target_section=xsection(address,640*480*4)
    assert target_section['writable'] and address>=target_section['virtual_address']+target_section['raw_size']
    framebuffer={'address':address,'bytes':640*480*4,'xbe_section':target_section['name'],'writable_zero_fill':True}
    text_checks=[]
    for name,obj in objects.items():
        for index,section in obj['sections'].items():
            if section['name']!='.text' or not section['size']:continue
            candidates={symbols[s['name']]['address']-s['value'] for s in obj['symbols'].values() if s['section']==index and s['name'] in symbols}
            assert len(candidates)==1,(name,index);address=next(iter(candidates));assert xsection(address,section['size'])['executable']
            mask=bytearray(b'\1'*section['size'])
            for fix in section['fixups']:mask[fix['offset']:fix['offset']+4]=bytes(4)
            actual=mapped_raw(xbe,mapped,address,section['size']);intermediate=pe_bytes(address,section['size'])
            assert actual==intermediate,(name,index)
            assert all(not mask[i] or section['body'][i]==actual[i] for i in range(section['size'])),(name,index)
            text_checks.append({'object':name,'section':index,'address':address,'bytes':section['size'],'nonrelocated_bytes':sum(mask),'masked_relocation_words':len(section['fixups'])})
    report={'status':'passed','scope':'Static generated asset bytes, nonrelocated authored code, image structure and framebuffer allocation; no target execution',
        'build_id':'MENU1-20260911-A','xbe':build['xbe'],'assets':asset_checks,'asset_bytes':sum(len(a) for a in arrays.values()),
        'framebuffer':framebuffer,'text_sections':text_checks,'text_bytes':sum(c['bytes'] for c in text_checks),
        'nonrelocated_text_bytes':sum(c['nonrelocated_bytes'] for c in text_checks),'mismatches':0,
        'script_sha256':sha(Path(__file__)),'checker_dependencies':{str(p.relative_to(ROOT)):sha(p) for p in (ROOT/'tools/inspect_xbe.py',ROOT/'native_prototype/xbox_viewer/audit_collision.py')},
        'limitations':'Relocation fields are masked in COFF comparisons; final PE and XBE code bytes are compared exactly. SDL/USB/kernel runtime and hardware scanout are unobserved.',
        'target_executed':False,'emulator_executed':False}
    (HERE/'menu_image_inspection.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':report['status'],'assets':len(asset_checks),'asset_bytes':report['asset_bytes'],'framebuffer':framebuffer,'text_sections':len(text_checks),'text_bytes':report['text_bytes'],'xbe':report['xbe']}))
if __name__=='__main__':main()
