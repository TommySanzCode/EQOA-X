"""Copy verified FRT5-F source inputs into new FRT6 paths without overwrites."""
import hashlib,json,shutil
from pathlib import Path
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parent
NATIVE=PROJECT.parent
ARCHIVE=NATIVE/'xemu_test/builds/frt5_f_374a30_complete'
PREFIX='workspace/native_prototype/frontend_iteration5/'

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    output=PROJECT/'xbox_scaffold_from_frt5_f.json'
    if output.exists():raise FileExistsError(output)
    manifest_path=ARCHIVE/'archive.json';manifest=json.loads(manifest_path.read_text())
    if manifest['xbe_sha256']!='374a309e766ee534a0afebd23009fc38845e5a5ae76181efc95aec539f2d9ac3':raise ValueError('Wrong predecessor archive')
    selected=[]
    for name,digest in manifest['files'].items():
        if not name.startswith(PREFIX):continue
        relative=Path(name[len(PREFIX):]);suffix=relative.suffix
        if relative.parts[0]=='xbox':
            if len(relative.parts)!=2 or suffix not in ('.cpp','.hpp','.c','.h','.py','.sh'):continue
            if relative.name in ('prepare_platform.py','prepare_inspection.py','compile_platform.py','compile_platform.sh','compile_movie.py','compile_movie.sh','storage.cpp','storage.hpp'):continue
        elif relative.parts[0]=='movie_source':
            if suffix not in ('.cpp','.hpp','.c','.h'):continue
        else:continue
        source=ARCHIVE/name;destination=PROJECT/relative
        if sha(source)!=digest:raise ValueError('Archived predecessor changed: '+name)
        if destination.exists() and sha(destination)!=digest:raise ValueError('Existing FRT6 input differs; never overwrite: '+str(destination))
        selected.append((source,destination,digest))
    rows=[]
    for source,destination,digest in selected:
        existed=destination.exists()
        if not existed:
            destination.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source,destination)
        if sha(destination)!=digest:raise ValueError('Copy verification failed')
        rows.append({'source':str(source),'target':str(destination),'sha256':digest,'existing_preserved':existed})
    output.write_text(json.dumps({'scope':'new source scaffold; no build or emulator launch',
        'predecessor_xbe_sha256':manifest['xbe_sha256'],'archive_manifest':str(manifest_path),
        'archive_manifest_sha256':sha(manifest_path),'files':rows},indent=2))
    print(json.dumps({'copied':sum(not r['existing_preserved'] for r in rows),'existing_preserved':sum(r['existing_preserved'] for r in rows),'report':str(output)}))

if __name__=='__main__':main()
