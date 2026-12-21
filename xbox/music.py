"""Copy the disc's interleaved ADPCM streams to the native Xbox filesystem."""
from pathlib import Path
from shutil import copyfile
HERE=Path(__file__).resolve().parent
def stage():
    root=HERE.parent/'extracted'
    output=HERE/'dist/EQOA'
    listing=[]
    for folder in ('BGM','MUSIC'):
        for source in sorted((root/folder).rglob('*.BGM')):
            # VIStreamAudioSprite uses MUSIC0\ and MUSIC1\ as virtual roots.
            rel=source.relative_to(root if folder=='BGM' else root/folder)
            path=output/rel
            path.parent.mkdir(parents=True,exist_ok=True)
            copyfile(source,path)
            listing.append(f'{source.relative_to(root)}\t{rel}\t{source.stat().st_size}')
    (HERE/'content').mkdir(exist_ok=True)
    (HERE/'content/music.tsv').write_text('\n'.join(listing)+'\n')
    print('Staged',len(listing),'original BGM streams')
if __name__=='__main__':stage()
