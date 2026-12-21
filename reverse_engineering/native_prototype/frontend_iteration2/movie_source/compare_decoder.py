"""Independent decode comparison; a difference is measured, not hidden as parity."""
from pathlib import Path
import collections,csv,hashlib,json,subprocess
import numpy as np
HERE=Path(__file__).resolve().parent
OUT=HERE/'decoder_host'
SOURCE=HERE.parent.parent/'front_end_fidelity/media_work/EQOA.PSS'
FFMPEG=Path('C:/ffmpeg/bin/ffmpeg.exe')
FFPROBE=FFMPEG.with_name('ffprobe.exe')
def read_exact(pipe,n):
    result=bytearray()
    while len(result)<n:
        data=pipe.read(n-len(result))
        if not data:break
        result.extend(data)
    return bytes(result)
def main():
    import zlib
    rows=list(csv.DictReader((OUT/'frames.csv').open(newline='')))
    command=[str(FFMPEG),'-hide_banner','-v','error','-threads','1','-i',str(SOURCE),'-map','0:v:0','-an','-vsync','0','-pix_fmt','yuv420p','-f','rawvideo','pipe:1']
    err=(OUT/'ffmpeg_decode.log').open('wb')
    proc=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=err)
    counts=collections.Counter();diff=[{'samples':0,'different':0,'sum_absolute':0,'maximum':0} for _ in range(3)]
    frame_bytes=640*448*3//2;frame=0;hashes=[hashlib.sha256() for _ in range(2)]
    with (OUT/'first60.yuv').open('rb') as candidate:
        while True:
            raw=read_exact(proc.stdout,frame_bytes)
            if not raw:break
            assert len(raw)==frame_bytes and frame<len(rows)
            counts['reference_frames']+=1
            planes=[raw[:640*448],raw[640*448:640*448*5//4],raw[640*448*5//4:]]
            exact=[]
            for i,(key,plane) in enumerate(zip(('crc_y','crc_u','crc_v'),planes)):
                match=zlib.crc32(plane)==int(rows[frame][key]);exact.append(match)
                counts['matching_'+key]+=int(match)
            counts['all_planes_matching']+=int(all(exact))
            if frame<60:
                theirs=raw;ours=read_exact(candidate,frame_bytes);assert len(ours)==frame_bytes
                hashes[0].update(ours);hashes[1].update(theirs)
                delta=np.abs(np.frombuffer(ours,dtype=np.uint8).astype(np.int16)-np.frombuffer(theirs,dtype=np.uint8).astype(np.int16))
                for d,a in zip(diff,(delta[:640*448],delta[640*448:640*448*5//4],delta[640*448*5//4:])):
                    d['samples']+=len(a);d['different']+=int(np.count_nonzero(a));d['sum_absolute']+=int(a.sum());d['maximum']=max(d['maximum'],int(a.max()))
            frame+=1
        assert candidate.read()==b''
    assert proc.wait()==0;err.close();assert frame==len(rows)==2893
    probe=subprocess.run([str(FFPROBE),'-v','error','-select_streams','v:0','-show_frames','-show_entries','frame=pts,width,height,pix_fmt,interlaced_frame,repeat_pict','-of','json',str(SOURCE)],capture_output=True,text=True,check=True)
    frames=json.loads(probe.stdout)['frames'];assert len(frames)==frame
    tagged=0
    for row,reference in zip(rows,frames):
        assert reference['width']==640 and reference['height']==448 and reference['pix_fmt']=='yuv420p' and reference['repeat_pict']==0
        if row['pts90k']:
            assert int(row['pts90k'])==reference['pts'];tagged+=1
    report={'status':'comparison complete','candidate':'unchanged libmpeg2 0.5.1 generic C','reference':'installed FFmpeg MPEG2 software decoder; default IDCT',
            'frame_order_and_present_pts_match':True,'tagged_frames_checked':tagged,'counts':dict(counts),'first60_plane_differences':diff,
            'first60_sha256':{'candidate':hashes[0].hexdigest(),'reference':hashes[1].hexdigest()},'command':command,
            'ffmpeg_version':subprocess.run([str(FFMPEG),'-version'],capture_output=True,text=True,check=True).stdout.splitlines()[0],
            'source_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),'ps2_execution':False,'xbox_execution':False,
            'limitation':'Different MPEG2 IDCT implementations may round differently. Neither independent host decoder establishes original PS2 decoded pixels.'}
    (OUT/'independent_comparison.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
if __name__=='__main__':main()
