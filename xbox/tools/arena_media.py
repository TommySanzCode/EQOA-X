"""Optionally prepare the owner's pinned community tracks for the original Xbox.

Supply the vanilla client's local music folder and an unused output path.
No networking, ISO access, server credentials or changes to the source cache.
"""
import argparse
import hashlib
import io
import struct
import tempfile
from pathlib import Path

# eqoa-rust-client-vanilla, crates/eqoa/src/arenamusic.rs and finale.rs.
ASSETS={
    'xmasboss.bgm':(5505024,'d523f0725674651b9c70232947924f12080fa35e909e11d283250febd5f4e1bb','ice.bgm'),
    'icetomb-end-v3.bgm':(68062024,'5a7cd1ad22b8394506f6862c0aaada9cb41b5b62b826b3b52730aea1afea8b7a','ice.fmv'),
}
FRAMES=44*24
AUDIO=48000*4//24
HEADER=24576
RECORD=124928
IMAGE=640*360//2

def convert_music(src,dst):
    # The upstream encoder alternates 16-byte ADPCM blocks. The disc
    # stream uses 64 KiB of left channel followed by 64 KiB of right.
    while b:=src.read(131072):
        if len(b)!=131072:raise ValueError('Incomplete stereo block')
        chunk=bytearray(len(b))
        for i in range(0,len(b),16):
            if b[i]>>4>4 or b[i]&15>12:raise ValueError('Invalid SPU header')
            offset=(i//32)*16+(65536 if i&16 else 0)
            chunk[offset:offset+16]=b[i:i+16]
            chunk[offset+1]=0
        dst.write(chunk)

def convert_film(src,dst):
    from PIL import Image
    if src.read(8)!=b'ICEEND01':raise ValueError('Unknown ending')
    pcm=src.read(AUDIO*FRAMES)
    if len(pcm)!=AUDIO*FRAMES:raise ValueError('Truncated soundtrack')
    header=struct.pack('<8s4I',b'EQXICE01',640,360,24,FRAMES)
    dst.write((header+pcm[:3*AUDIO]).ljust(HEADER,b'\0'))
    for i in range(FRAMES):
        n=int.from_bytes(src.read(4),'little')
        if not 4<=n<=1000000:raise ValueError('Wrong frame size')
        data=src.read(n)
        if len(data)!=n or data[:2]!=b'\xff\xd8' or data[-2:]!=b'\xff\xd9':raise ValueError('Truncated frame')
        with Image.open(io.BytesIO(data),formats=('JPEG',)) as picture:
            if picture.size!=(960,540) or picture.mode!='RGB':raise ValueError('Wrong image format')
            b=io.BytesIO()
            picture.resize((640,360),Image.Resampling.LANCZOS).save(b,'DDS',pixel_format='DXT1')
            dds=b.getvalue()
            if len(dds)!=128+IMAGE or dds[84:88]!=b'DXT1':raise ValueError('Expected Pillow DXT1 support')
        # Three audio blocks of look-ahead. Audio comes first for fast
        # catch-up when a video frame is skipped.
        audio=pcm[(i+3)*AUDIO:(i+4)*AUDIO]
        dst.write((audio.ljust(AUDIO,b'\0')+dds[128:]).ljust(RECORD,b'\0'))
    if src.read(1):raise ValueError('Unexpected data after the last frame')

def prepare(cache,output):
    files=[(cache/name,meta) for name,meta in ASSETS.items() if (cache/name).is_file()]
    if not files:raise ValueError('No supported files in this music folder')
    if output.exists():raise FileExistsError('Choose an unused output folder')
    output.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        stage=Path(temp)/'data'
        stage.mkdir()
        for f,(size,digest,target) in files:
            if f.stat().st_size!=size:raise ValueError('Unexpected size for '+f.name)
            data=f.read_bytes()
            if hashlib.sha256(data).hexdigest()!=digest:raise ValueError('Unsupported version of '+f.name)
            with (stage/target).open('xb') as dest:
                (convert_music if target=='ice.bgm' else convert_film)(io.BytesIO(data),dest)
            print('Prepared',target)
        output.mkdir()
        stage.rename(output/'data')

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('music',type=Path,help='Local community music cache')
    parser.add_argument('output',type=Path,help='New staging directory')
    args=parser.parse_args()
    prepare(args.music,args.output)

if __name__=='__main__':main()
