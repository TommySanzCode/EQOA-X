"""Build the server's local ground, water, weather, walls, melee reach and timing tables.
Use extracted assets only. No service processes or network access are required.
"""
from pathlib import Path
import json
import subprocess
from prepare import SERVER_DIR,LOCAL, ROOT, go_env

def main():
    server=SERVER_DIR
    target=ROOT.parent/'dist/PC/worlds'
    target.mkdir(exist_ok=True,parents=True)
    data=ROOT.parent.parent/'extracted'
    paths=['DATA/TUNARIA','DATA2/RATHE','DATA2/ODUS','DATA2/LAVASTM','DATA2/PLANESKY','DATA3/SECRETS']
    # Keep upstream read-only. Point its two model readers at the unmodified
    # extracted CHAR.ESF file via a Go build overlay.
    replacements={}
    for name in ('main','swings'):
        p=server/f'cmd/modelbake/{name}.go'
        new=LOCAL/f'modelbake_{name}.go'
        new.write_text(p.read_text(encoding='utf-8').replace('esf.OpenISOFile(iso, "CHAR.ESF")','esf.Open(iso)'),encoding='utf-8')
        replacements[str(p)]=str(new)
    # Upstream reserves -world for extra maps. Accept original world numbers
    # because this build supplies extracted files rather than an ISO path.
    src=server/'cmd/groundbake/main.go'
    ground=LOCAL/'groundbake_main.go'
    ground.write_text(src.read_text(encoding='utf-8').replace('n < 6 || n > 255','n < 0 || n > 255')
                      .replace("N a world past the disc's six","N in 0..255"),encoding='utf-8')
    replacements[str(src)]=str(ground)
    overlay=LOCAL/'bake.json'
    overlay.write_text(json.dumps({'Replace':replacements}))
    env=go_env()
    env.update(GOPROXY='off',GOMEMLIMIT='3GiB')
    for tool in ['modelbake','groundbake']:
        subprocess.run([LOCAL/'go/bin/go.exe','build','-overlay='+str(overlay),'-mod=readonly',
                        '-buildvcs=false','-trimpath','-o',LOCAL/(tool+'.exe'),'./cmd/'+tool],
                       cwd=server,env=env,check=True)
    for flag,filename in [('-out','models.txt'),('-swings','swings.txt')]:
        subprocess.run([LOCAL/'modelbake.exe','-iso',data/'DATA/CHAR.ESF',flag,target/filename],env=env,check=True)
    args=[LOCAL/'groundbake.exe','-out',target/'ground']
    for i,asset in enumerate(paths):
        args+=['-world',f'{i}={data}/{asset}.ESF']
    subprocess.run(args,env=env,check=True)

if __name__=='__main__':
    main()
