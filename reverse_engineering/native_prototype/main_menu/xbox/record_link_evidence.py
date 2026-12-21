"""Inspect authored COFF objects, link map and resulting images without execution."""
from pathlib import Path
import hashlib,json,re,struct
HERE=Path(__file__).resolve().parent
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def undefined_symbols(path):
    data=path.read_bytes();machine,_,_,offset,count,_,_=struct.unpack_from('<HHIIIHH',data);assert machine==0x14c
    strings=offset+count*18;result=[];index=0
    while index<count:
        raw,value,section,typ,storage,aux=struct.unpack_from('<8sIhHBB',data,offset+18*index)
        if raw[:4]==b'\0'*4:
            start=strings+struct.unpack_from('<I',raw,4)[0];name=data[start:data.index(0,start)].decode()
        else:name=raw.rstrip(b'\0').decode()
        if section==0 and storage==2 and value==0:result.append(name)
        index+=1+aux
    return sorted(set(result))
def main():
    deps=json.loads((HERE/'dependencies.json').read_text(encoding='utf-8'))
    objects={name:{'sha256':sha(HERE/f'objects/{name}.obj'),'dependencies':paths,
        'undefined_symbols':undefined_symbols(HERE/f'objects/{name}.obj')} for name,paths in deps['translation_units'].items()}
    for path,record in deps['files'].items():assert sha(Path(path))==record['sha256'],path
    publics={};pattern=r'^\s+([0-9a-fA-F]{4}):([0-9a-fA-F]{8})\s+(\S+)\s+([0-9a-fA-F]{16})\s+(.+?)\s*$'
    for line in (HERE/'main.map').read_text(encoding='utf-8').splitlines():
        match=re.match(pattern,line)
        if match:
            segment,offset,name,address,owner=match.groups()
            publics[name]={'va':int(address,16),'segment':int(segment,16),'offset':int(offset,16),'owner':owner}
    direct=sorted(set(symbol for obj in objects.values() for symbol in obj['undefined_symbols']))
    unresolved=[name for name in direct if name not in publics];assert not unresolved,unresolved
    loaded=[]
    for archive,member,reason in re.findall(r'^lld: Loaded ([^\r\n(]+)\(([^\r\n)]+)\) for ([^\r\n]+)',(HERE/'build.log').read_text(encoding='utf-8'),re.M):
        loaded.append({'archive':archive,'member':member,'reason_symbol':reason,'final_map_symbol':publics.get(reason)})
    images={}
    for relative in ('main.exe','bin/default.xbe'):
        image=(HERE/relative).read_bytes();marker=b'MENU1-20260911-A';offsets=[];offset=0
        while (offset:=image.find(marker,offset))>=0:offsets.append(offset);offset+=len(marker)
        assert offsets,relative
        images[relative]={'bytes':len(image),'sha256':sha(HERE/relative),'build_id_offsets':offsets}
    report={'scope':'Authored object references, compiler dependencies, final map and archive load trace; no target execution',
        'build_id':'MENU1-20260911-A','script_sha256':sha(Path(__file__)),'objects':objects,'dependencies':deps,
        'direct_undefined_name_count':len(direct),'direct_names_resolved_in_map':{name:publics[name] for name in direct},
        'unresolved_direct_names':unresolved,'archive_load_events':loaded,'archive_load_event_count':len(loaded),
        'entry':publics['_WinMainCRTStartup'],'main':publics['_main'],'images':images,
        'map_sha256':sha(HERE/'main.map'),'build_log_sha256':sha(HERE/'build.log'),
        'kernel_import_boundary':'Kernel ordinal imports remain a loader/runtime boundary. Link inspection does not prove hardware behavior.',
        'target_executed':False,'emulator_executed':False}
    (HERE/'link_evidence.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'dependencies':deps['unique_files'],'resolved_direct_names':len(direct),'archive_load_events':len(loaded),'images':images}))
if __name__=='__main__':main()
