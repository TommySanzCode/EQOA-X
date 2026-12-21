"""Read-only comparison of a frozen Xbox playtest, including XDVDFS content."""
from pathlib import Path, PurePosixPath
from zipfile import ZipFile
from hashlib import sha256, file_digest
import argparse,json,struct,sqlite3

def check(ok,what):
    if not ok:raise ValueError(what)

def digest(path):
    with path.open('rb') as f:return file_digest(f,'sha256').hexdigest()

def xbox_image(path, *, extents=None):
    """Hash XDVDFS files and optionally retain the raw byte spans for local replay."""
    result={}
    limit=path.stat().st_size
    visited=set()
    with path.open('rb') as disc:
        disc.seek(32*2048)
        magic,sector,size=struct.unpack('<20sII',disc.read(28))
        check(magic==b'MICROSOFT*XBOX*MEDIA','No XDVDFS volume')
        def directory(root,lba,n):
            check(lba not in visited and 0<n<=min(2**22,limit-lba*2048),'Invalid directory')
            visited.add(lba)
            disc.seek(lba*2048);table=disc.read(n)
            stack=[0];found=set()
            while stack:
                p=stack.pop()
                check(p not in found and p+14<=n,'Invalid directory tree')
                found.add(p)
                left,right,at,length,flags,k=struct.unpack_from('<HHIIBB',table,p)
                check(k and p+14+k<=n and at*2048+length<=limit,'Invalid record')
                tag=table[p+14:p+14+k].decode('ascii')
                check(tag not in ('.','..') and not any(c in tag for c in '/\\:'),'Unsafe member')
                name=(root+tag).lower()
                stack.extend(i*4 for i in (left,right) if i)
                if flags&16:
                    if length:directory(name+'/',at,length)
                else:
                    check(name not in result,'Duplicate member')
                    if extents is not None:extents[name]=(at*2048,length)
                    disc.seek(at*2048);h=sha256()
                    while length:
                        data=disc.read(min(length,2**20));check(data,'Truncated file')
                        h.update(data);length-=len(data)
                    result[name]=h.hexdigest()
        directory('',sector,size)
    return result

def verify(base,candidate=None):
    check(not (base/'BUILD-IN-PROGRESS.txt').exists(),'Still being prepared')
    sums={}
    for line in (base/'SHA256SUMS.txt').read_text().splitlines():
        h,name=line.split('  ')
        check(Path(name).name==name and h==digest(base/name),name)
        sums[name]=h
    check(len(sums)==5,'Expected five release files')
    print('All five release SHA-256 hashes match',flush=True)
    contents={}
    for name in sums:
        if not name.endswith('.zip'):continue
        rows={}
        with ZipFile(base/name) as z:
            for info in z.infolist():
                key=PurePosixPath(info.filename)
                check('..' not in key.parts and not key.is_absolute() and '\\' not in info.filename,info.filename)
                if info.is_dir():continue
                check(info.filename not in rows,'Duplicate file')
                check(not set(key.parts)&{'save','backups','runs','.git'},'Runtime directory')
                check(key.name not in ('world.db','server-identity.bin','world.lock','SESSION.TXT','SERVERS.TXT'),'Runtime file')
                with z.open(info) as f:rows[info.filename]=file_digest(f,'sha256').hexdigest()
        print(name,len(rows),'files passed CRC',flush=True)
        contents[name]=rows
    for name in ('Frontiers-Host-Windows.zip','Frontiers-Community-Host-Windows.zip'):
        rows=contents[name]
        check(rows['Frontiers-Host/Frontiers-Server-Source.zip']==sums['Frontiers-Server-Source.zip'],'Wrong bundled source')
        check(any('/worlds/' in n for n in rows)==(name=='Frontiers-Host-Windows.zip'),'World table separation')
        for f in ('initial.db','session.exe','gameserver.exe','Start-Server.cmd'):
            check(rows['Frontiers-Host/'+f]==digest(base/'Frontiers-Host'/f),'Mismatched host '+f)
    uri=(base/'Frontiers-Host/initial.db').resolve().as_uri()+'?mode=ro&immutable=1'
    db=sqlite3.connect(uri,uri=True)
    try:
        for table in ['accountinfo','characters']:
            check(db.execute('select count(*) from '+table).fetchone()==(0,),'Nonempty seed '+table)
    finally:db.close()
    print('Packaged source and seed checked',flush=True)
    archived={name[5:].lower():value for name,value in contents['Frontiers-Xbox.zip'].items() if name.startswith('EQOA/')}
    installed={file.relative_to(base/'EQOA').as_posix().lower() for file in (base/'EQOA').rglob('*') if file.is_file()}
    check(installed==set(archived),'Installed files differ from Xbox package')
    for name,value in archived.items():
        check(digest(base/'EQOA'/name)==value,'Folder mismatch '+name)
    boot=json.loads((base/'build-details/boot.json').read_text())
    client=json.loads((base/'build-details/client.json').read_text())
    check(boot['xbe']==archived['default.xbe'],'Launcher identity')
    check(client['client_sha256']==archived['client.xbe'],'Client identity')
    for leaf,value in boot['assets'].items():
        check(archived.get(leaf.lower())==value,'Intro media '+leaf)
    if 'backdrop_sha256' in client:
        check(client['backdrop_sha256']==archived.get('data/title.ui'),'Live title sheets')
        check(boot['audio']==client['audio'],'Mismatched Xbox sound modes')
        for part,label in [('client','_frontiers_stage'),('boot','_frontiers_startup')]:
            check(label in (base/'build-details'/(part+'.map')).read_text(),part+' startup symbols')
        print('Both Xbox executables, intro, music and title menu match build records',flush=True)
    disc=xbox_image(base/'EQOA-Frontiers.iso')
    # export.py excludes conversion reports from the player ZIP. Older local
    # images include these small records. Verify every extra against the build
    # inputs and list them separately from the player data.
    reports={'data/actors.tsv','data/actors.txt'}|{f'data/w{i}.txt' for i in range(7)}
    extra=sorted(set(disc)-set(archived))
    if 'backdrop_sha256' in client:check(not extra,'Unlisted files on Xbox disc')
    for k in extra:
        check(k in reports and disc[k]==digest(base.parents[1]/'EQOA'/k),'Unexpected disc file '+k)
    check(all(disc.get(k)==v for k,v in archived.items()),'XDVDFS changed or missing player data')
    print('XDVDFS, ZIP and expanded folder agree for all',len(archived),'Xbox files',flush=True)
    if extra:print('Additional build reports on image checked against source',extra,flush=True)
    if candidate:
        report=json.loads(candidate.read_text())
        check(report['xbe']==archived['client.xbe'],'Tested XBE differs')
        check(report['disc']==digest(candidate.with_name(candidate.name.removesuffix('-pack.json')+'.iso')),'Test image changed')
        print('Test client matches',report['xbe'],flush=True)
    return {'packages':sums,'player_files':len(archived),'extra_reports':extra,'xbe':archived['client.xbe'],
            'boot':archived['default.xbe'],'audio':boot.get('audio'),'seed_accounts':0,'seed_characters':0}

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('release',type=Path)
    parser.add_argument('--pack',type=Path)
    parser.add_argument('--record',type=Path)
    args=parser.parse_args()
    result=verify(args.release.resolve(),args.pack)
    if args.record:
        with args.record.open('x') as f:json.dump(result,f,indent=2)
