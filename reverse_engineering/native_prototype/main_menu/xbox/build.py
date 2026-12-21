"""Compile a new menu XBE against existing nxdk archives; never execute it."""
from pathlib import Path
import hashlib,json,os,struct,subprocess,sys,time
HERE=Path(__file__).resolve().parent
MENU=HERE.parent
NATIVE=MENU.parent
ROOT=NATIVE.parent
SDK=ROOT/'vendor/nxdk'
sys.path.insert(0,str(NATIVE/'nxdk_build'))
from build_sample import short_posix,REVISION
TOOLS=Path('C:/msys64/mingw64/bin')
UNITS=('main','menu_render')
LIBS=['lib/libSDL2.lib','lib/nxdk_usb.lib','lib/xboxkrnl/libxboxkrnl.lib','lib/libpdclib.lib','lib/libwinapi.lib','lib/libnxdk_hal.lib','lib/libnxdk.lib','lib/libxboxrt.lib']
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def write(name,data):(HERE/name).write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
def run(command,**kwargs):return subprocess.run(command,creationflags=subprocess.CREATE_NO_WINDOW,**kwargs)
def output(command):return run(command,text=True,capture_output=True,check=True,timeout=30).stdout
def preserved():
    records={}
    for project in ('camera_state','camera_room','camera_dynamics','camera_sequence','camera_view','camera_xbox_objects','camera_xbox_link','walk_orientation','walk_physics','walk_xbox_link','collision_skitter','skitter_xbox_link','terrain_retry','terrain_retry_xbox'):
        checkpoint=NATIVE/project/'checkpoint.json';records[str(checkpoint)]=sha(checkpoint)
        for record in json.loads(checkpoint.read_text(encoding='utf-8'))['files']:
            path=NATIVE/project/record['path'];records[str(path)]=sha(path)
    for relative in ('xbox_viewer/bin/default.xbe','xbox_viewer/sphere_checkpoint.json'):
        path=NATIVE/relative;records[str(path)]=sha(path)
    for path in sorted((NATIVE/'runtime_evidence').rglob('*')):
        if path.is_file() and '__pycache__' not in path.parts:records[str(path)]=sha(path)
    return records
def pe_summary(path):
    data=path.read_bytes();pe=struct.unpack_from('<I',data,0x3c)[0];assert data[pe:pe+4]==b'PE\0\0'
    machine,count,stamp,sptr,nsyms,opt,flags=struct.unpack_from('<HHIIIHH',data,pe+4)
    o=pe+24;assert machine==0x14c and struct.unpack_from('<H',data,o)[0]==0x10b
    entry=struct.unpack_from('<I',data,o+16)[0];base=struct.unpack_from('<I',data,o+28)[0]
    sections=[]
    for i in range(count):
        name,vs,va,size,ptr,rptr,lptr,nr,nl,ch=struct.unpack_from('<8sIIIIIIHHI',data,o+opt+i*40)
        assert ptr+size<=len(data)
        sections.append({'name':name.rstrip(b'\0').decode(),'rva':va,'virtual_bytes':vs,'raw_bytes':size,'raw_offset':ptr,
            'characteristics':f'0x{ch:08x}','readable':bool(ch&0x40000000),'writable':bool(ch&0x80000000),
            'executable':bool(ch&0x20000000),'sha256':hashlib.sha256(data[ptr:ptr+size]).hexdigest()})
    return {'file_bytes':len(data),'sha256':sha(path),'machine':'I386','image_base':base,'entry_rva':entry,'entry_va':base+entry,
        'size_of_image':struct.unpack_from('<I',data,o+56)[0],'stack_reserve':struct.unpack_from('<I',data,o+72)[0],
        'stack_commit':struct.unpack_from('<I',data,o+76)[0],'sections':sections}
def dependencies():
    files={};units={}
    for name in UNITS:
        raw=(HERE/f'objects/{name}.d').read_text(encoding='utf-8').replace('\\\n',' ')
        paths=[]
        for text in raw.split(': ',1)[1].split():
            if text.startswith('/') and len(text)>2 and text[2]=='/':text=text[1]+':'+text[2:]
            path=Path(text)
            if not path.is_absolute():path=HERE/path
            path=path.resolve();assert path.is_file(),str(path)
            paths.append(str(path));files[str(path)]={'bytes':path.stat().st_size,'sha256':sha(path)}
        units[name]=paths
    write('dependencies.json',{'translation_units':units,'files':files,'unique_files':len(files)})
    return files
def main():
    pins=json.loads((HERE/'pins.json').read_text(encoding='utf-8'))
    assert pins['host_tests_and_source_review_complete'] is True
    for relative,digest in pins['inputs'].items():assert sha(MENU/relative)==digest,relative
    control_report=json.loads((HERE/'host_test/verification.json').read_text(encoding='utf-8'))
    assert control_report['result']['status']=='passed'
    for relative,digest in control_report['sources'].items():assert sha(MENU/relative)==digest,relative
    before=preserved();libpins={name:sha(SDK/name) for name in LIBS}
    assert output(['git','-C',str(SDK),'rev-parse','HEAD']).strip()==REVISION
    sdk_before=output(['git','-C',str(SDK),'status','--porcelain','--untracked-files=no'])
    env=dict(os.environ);env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_NXDK_DIR=short_posix(SDK),EQOA_LINK_DIR=short_posix(HERE))
    command=['C:/msys64/usr/bin/bash.exe','--login',short_posix(HERE/'build.sh')];start=time.monotonic()
    built=run(command,cwd=HERE,env=env,text=True,capture_output=True,timeout=180)
    (HERE/'build.log').write_text(built.stdout+built.stderr,encoding='utf-8')
    report={'status':'linked' if built.returncode==0 else 'build_failed','exit_code':built.returncode,'seconds':round(time.monotonic()-start,3),
        'command':command,'sdk_revision':REVISION,'inputs':pins,'sdk_archives':libpins,'compiler_sha256':sha(TOOLS/'clang.exe'),
        'nxdk_cxx_sha256':sha(SDK/'bin/nxdk-cxx'),'nxdk_link_sha256':sha(SDK/'bin/nxdk-link'),'cxbe_sha256':sha(SDK/'tools/cxbe/cxbe.exe'),
        'target':'i386-pc-win32','cpu':'pentium3','no_fast_math':True,'fp_contract':'off','mfpmath':'sse','icf':False,
        'build_id':'MENU1-20260911-A','target_executed':False,'emulator_executed':False,
        'sources':{name:sha(HERE/name) for name in ('main.cpp','controls.hpp','presentation.hpp','build.sh','build.py')},
        'software_framebuffer_bytes':640*480*4,'framebuffer_format':'0xAARRGGBB, 640x480; alpha ignored by display',
        'controller_test':control_report}
    assert before==preserved(),'Previous sealed artifact changed'
    for relative,digest in libpins.items():assert sha(SDK/relative)==digest,relative
    for relative,digest in pins['inputs'].items():assert sha(MENU/relative)==digest,relative
    sdk_after=output(['git','-C',str(SDK),'status','--porcelain','--untracked-files=no']);assert sdk_before==sdk_after
    report.update(preserved_file_count=len(before),preserved_before_after=before,sdk_tracked_status_before=sdk_before,sdk_tracked_status_after=sdk_after)
    write('build_report.json',report)
    if built.returncode:
        print((HERE/'build.log').read_text(encoding='utf-8')[-12000:]);raise SystemExit(built.returncode)
    report['pe']=pe_summary(HERE/'main.exe');xbe=HERE/'bin/default.xbe'
    report['xbe']={'bytes':xbe.stat().st_size,'sha256':sha(xbe),'magic':xbe.read_bytes()[:4].decode()}
    tenv=dict(os.environ);tenv['PATH']=str(TOOLS)+os.pathsep+tenv.get('PATH','')
    for name in UNITS:
        obj=HERE/f'objects/{name}.obj'
        for tool,args in [('readobj',['--file-headers','--sections','--symbols','--relocations','--coff-directives']),('objdump',['-d','-r'])]:
            result=run([str(TOOLS/f'llvm-{tool}.exe'),*args,str(obj)],env=tenv,text=True,capture_output=True,timeout=30)
            assert result.returncode==0,result.stderr
            (HERE/f'objects/{name}.{tool}.txt').write_text(result.stdout,encoding='utf-8')
    result=run([str(TOOLS/'llvm-readobj.exe'),'--file-headers','--sections','--coff-imports','--coff-exports',str(HERE/'main.exe')],env=tenv,text=True,capture_output=True,timeout=30)
    assert result.returncode==0,result.stderr
    (HERE/'linked_pe.txt').write_text(result.stdout,encoding='utf-8')
    report['objects']={name:{'bytes':(HERE/f'objects/{name}.obj').stat().st_size,'sha256':sha(HERE/f'objects/{name}.obj')} for name in UNITS}
    report['map_sha256']=sha(HERE/'main.map');report['dependency_files']=len(dependencies())
    write('build_report.json',report)
    print(json.dumps({key:report[key] for key in ('status','build_id','xbe','preserved_file_count','dependency_files')},indent=2))
if __name__=='__main__':main()
