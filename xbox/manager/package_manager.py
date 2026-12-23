# SPDX-License-Identifier: AGPL-3.0-or-later
"""Build the two private import tools and host, then freeze one Windows desktop application."""
import argparse
from pathlib import Path
import os
import sys
import subprocess
import shutil
import importlib.metadata
import tempfile

HERE=Path(__file__).resolve().parent
XBOX=HERE.parent
sys.path.insert(0,str(XBOX))
sys.path.insert(0,str(XBOX/'server'))
import extra_worlds
from build_world import SERVER_DIR,tools,overlay,LOCAL


def compile_payload(payload, offline):
    payload.mkdir(exist_ok=True,parents=True)
    go,env=tools(False,offline)
    server=SERVER_DIR
    patch=overlay(server,True)
    # A host needs the world and ground builders. Conversion-only models
    # and their art recipes are supplied with the separate offline kit.
    extra_worlds.tools(server,go,env,payload,bake=True)
    for name in ('gameserver','modelbake'):
        args=[go,'build','-mod=readonly','-trimpath','-buildvcs=false','-ldflags=-s -w']
        if name=='gameserver':
            args.append('-overlay='+str(patch))
        subprocess.run([*args,'-o',payload/(name+'.exe'),'./cmd/'+name],cwd=server,env=env,check=True)
    env=os.environ.copy()
    if Path('C:/msys64/mingw64/bin').exists():
        env['PATH']=r'C:\msys64\mingw64\bin;'+env['PATH']
    # rustc uses the last matching prefix. A project or build cache under
    # the home directory must be normalized before that wider rule wins.
    target=Path(env.get('CARGO_TARGET_DIR',XBOX/'host/target')).resolve()
    env['CARGO_TARGET_DIR']=str(target)
    prefixes=((Path.home(),'home'),(XBOX,'xbox'),(target,'target'))
    flags=['--remap-path-prefix='+str(path)+'='+name for path,name in prefixes]
    flags.append('-Clink-arg=-Wl,--no-insert-timestamp')
    env["CARGO_ENCODED_RUSTFLAGS"]='\x1f'.join(flags)
    args=['cargo','+stable-x86_64-pc-windows-gnu','build','--locked','--release','--bin','session']
    if offline:
        args.append('--offline')
    subprocess.run(args,cwd=XBOX/'host',check=True,env=env)
    shutil.copyfile(target/'release/session.exe',payload/'session.exe')
    for name in ['host.ini','config.yaml']:
        shutil.copyfile(XBOX/'server'/name,payload/name)


def notices(to):
    from dependency_notices import collect
    to.mkdir(parents=True,exist_ok=True)
    collect(XBOX,to)
    for project,src in {
            'server':SERVER_DIR,'esf':LOCAL/'go-eqoa-esf-tools',
            'client':XBOX/'references/eqoa-rust-client-vanilla'}.items():
        for name in ['NOTICE','LICENSE']:
            shutil.copyfile(src/name,to/f'{project}-{name}.txt')
    for name in ('PyYAML','pyinstaller'):
        dist=importlib.metadata.distribution(name)
        for path in dist.files or []:
            if path.name.lower().startswith(('license','copying')) and '.dist-info' in str(path):
                shutil.copyfile(dist.locate_file(path),to/f'{name}-{path.name}.txt')
    for lib in ('tcl8.6','tk8.6'):
        p=Path(sys.base_prefix)/'tcl'/lib/'license.terms'
        if p.exists():
            shutil.copyfile(p,to/(lib+'.txt'))
    shutil.copyfile(Path(sys.base_prefix)/'LICENSE.txt',to/'python.txt')
    shutil.copyfile(XBOX/'SOURCES.md',to/'SOURCES.md')
    shutil.copyfile(HERE/'README.md',to/'Server guide.md')
    shutil.copyfile(HERE/'GM-TOOLS.md',to/'GM-TOOLS.md')
    g=Path(os.environ.get('GOROOT',LOCAL/'go'))/'LICENSE'
    if not g.is_file():
        g=Path(subprocess.check_output(['go','env','GOROOT'],text=True).strip())/'LICENSE'
    shutil.copyfile(g,to/'Go.txt')


def version_info(path):
    """Use the same release number for Explorer and the manager window."""
    import ast
    tree = ast.parse((HERE/'server_manager.py').read_text(encoding='utf-8'))
    version, = [ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id=='VERSION' for t in n.targets)]
    parts = tuple(int(n) for n in version.split('.'))+(0,)
    if len(parts)!=4 or not all(0<=n<=65535 for n in parts):
        raise ValueError('Invalid manager version')
    labels={'FileDescription':'EQOA-X Server Manager','FileVersion':version,
            'ProductName':'EQOA-X','ProductVersion':version,'OriginalFilename':'EQOA-X-Server.exe'}
    strings=','.join(f'StringStruct({k!r},{v!r})' for k,v in labels.items())
    path.write_text(f"""VSVersionInfo(
 ffi=FixedFileInfo(filevers={parts},prodvers={parts},mask=63,flags=0,OS=0x40004,fileType=1,subtype=0,date=(0,0)),
 kids=[StringFileInfo([StringTable('040904b0',[{strings}])]),
       VarFileInfo([VarStruct('Translation',[1033,1200])])])""",encoding='utf-8')
    return path


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,default=XBOX/'dist/work-0.15.1')
    p.add_argument('--out',type=Path,default=XBOX/'dist/release-0.15.1')
    p.add_argument('--offline',action='store_true')
    p.add_argument('--freeze-only',action='store_true',help='reuse the four freshly built programs')
    p.add_argument('--payload-only',action='store_true')
    args=p.parse_args()
    work=args.work.resolve()
    payload=work/'payload'
    if not args.freeze_only:
        compile_payload(payload,args.offline)
    if args.payload_only:
        return
    out=args.out.resolve()
    out.mkdir(exist_ok=True,parents=True)
    frozen=work/'freeze'
    frozen.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as temp:
        note=Path(temp)/'notices'
        notices(note)
        cmd=[sys.executable,'-m','PyInstaller','--noconfirm','--noupx','--name','EQOA-X-Server',
             '--onefile','--windowed','--distpath',out,'--specpath',frozen,'--workpath',frozen/'build',
             '--log-level','WARN','--version-file',version_info(Path(temp)/'version.txt'),'--add-data',f'{note};payload/notices',
             '--icon',XBOX/'branding/eqoax.ico','--add-data',f'{XBOX/"branding/eqoax.ico"};payload']
        cmd+=['--paths',str(XBOX),'--add-data',f'{payload/"recipes"};payload/recipes']
        for name in ('host.ini','config.yaml','session.exe','gameserver.exe','modelbake.exe','groundbake.exe','worldbuild.exe'):
            cmd+=['--add-data',f'{payload/name};payload']
        subprocess.run([*cmd,HERE/'server_manager.py'],cwd=HERE,check=True)
    print('Server executable:',out/'EQOA-X-Server.exe')

if __name__=='__main__':
    main()
