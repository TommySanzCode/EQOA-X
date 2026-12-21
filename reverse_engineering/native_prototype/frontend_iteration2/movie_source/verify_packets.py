"""Read the unchanged original PSS; check portable packet/PCM helpers on host."""
import collections,csv,hashlib,json,os,struct,subprocess,sys,zlib
from pathlib import Path
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
NATIVE=HERE.parent.parent
MEDIA=NATIVE/'front_end_fidelity/media_work'
ROOT=NATIVE.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
source=MEDIA/'EQOA.PSS';audio=MEDIA/'EQOA.audio.ss2'
before={str(p):sha(p) for p in (source,audio)}
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
compiler='C:/msys64/mingw64/bin/g++.exe';exe=HERE/'packet_test.exe';pcm=HERE/'original_movie_interleaved.pcm'
r=subprocess.run([compiler,'-std=c++17','-O2','-Wall','-Wextra','-Werror',str(HERE/'pss_packet.cpp'),str(HERE/'packet_test.cpp'),'-o',str(exe)],env=env,capture_output=True,text=True)
(HERE/'host_compile.log').write_text(r.stdout+r.stderr,encoding='utf-8');r.check_returncode()
r=subprocess.run([str(exe),str(source),str(pcm),str(HERE/'packet_timestamps.csv')],env=env,capture_output=True,text=True,check=True)
report=json.loads(r.stdout)
# Separate streaming Python walk verifies every CSV record, payload checksum and
# timestamp by direct packed-field extraction; the original source stays read-only.
records=list(csv.DictReader((HERE/'packet_timestamps.csv').open(newline='')))
counts=collections.Counter();vcrc=acrc=0;offset=0;timings={0xe0:[],0xbd:[]}
def pts(b):
    # Assemble the five bytes as40 bits; discard each marker/prefix field.
    word=int.from_bytes(b,'big')
    return ((word>>33)&7)<<30 | ((word>>17)&0x7fff)<<15 | ((word>>1)&0x7fff)
with source.open('rb') as f:
    for row in records:
        p=f.read(4);code=p[3]
        if code==0xba:
            p+=f.read(10);p+=f.read(p[13]&7)
        elif code!=0xb9:
            p+=f.read(2);p+=f.read(int.from_bytes(p[4:6],'big'))
        assert int(row['offset'])==offset and int(row['stream'])==code and int(row['packet_bytes'])==len(p)
        counts[f'{code:02x}']+=1;offset+=len(p)
        if code in (0xe0,0xbd):
            header_end=9+p[8];payload=p[header_end+(4 if code==0xbd else 0):]
            assert len(payload)==int(row['payload_bytes'])
            flags=(p[7]&0xc0)>>6
            if flags in (2,3):assert int(row['pts90k'])==pts(p[9:14]);timings[code].append(pts(p[9:14]))
            else:assert row['pts90k']==''
            if flags==3:assert int(row['dts90k'])==pts(p[14:19])
            else:assert row['dts90k']==''
            if code==0xe0:vcrc=zlib.crc32(payload,vcrc)
            else:acrc=zlib.crc32(payload,acrc)
    assert f.read()==b''
assert offset==source.stat().st_size and vcrc==report['video_crc32'] and acrc==report['audio_crc32']
# Full PCM conversion through installed trusted FFmpeg is lossless block reorder.
command=['C:/ffmpeg/bin/ffmpeg.exe','-hide_banner','-v','error','-i',str(audio),'-c:a','pcm_s16le','-f','s16le','pipe:1']
process=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
trusted=hashlib.sha256();trusted_bytes=0
with pcm.open('rb') as candidate:
    while True:
        chunk=process.stdout.read(65536)
        if not chunk:break
        assert candidate.read(len(chunk))==chunk
        trusted.update(chunk);trusted_bytes+=len(chunk)
    assert candidate.read()==b''
stderr=process.stderr.read().decode();assert process.wait()==0,stderr
assert sha(pcm)==trusted.hexdigest() and trusted_bytes==report['pcm_frames']*4
probe=subprocess.run(['C:/ffmpeg/bin/ffprobe.exe','-v','error','-select_streams','v:0','-show_packets','-show_entries','packet=pts,dts','-of','json',str(source)],capture_output=True,text=True,check=True)
host_packets=json.loads(probe.stdout)['packets']
host_pts={int(p['pts']) for p in host_packets if 'pts' in p}
assert set(timings[0xe0])<=host_pts
report.update(status='passed',source_sha256=before,original_media_unchanged=before=={str(p):sha(p) for p in (source,audio)},
    packet_counts=dict(counts),cpp_python_all_packet_records_match=True,
    timings={f'{c:02x}':{'count':len(t),'first':t[0],'last':t[-1],'min':min(t),'max':max(t)} for c,t in timings.items()},
    ffprobe_video_packets=len(host_packets),all_video_pes_pts_found_in_ffprobe=True,
    pcm_bytes=trusted_bytes,pcm_sha256=trusted.hexdigest(),full_pcm_matches_ffmpeg=True,ffmpeg_command=command,
    target_execution=False,emulator_execution=False,video_decoding=False,
    code_sha256={p.name:sha(p) for p in (HERE/'pss_packet.hpp',HERE/'pss_packet.cpp',HERE/'packet_test.cpp')})
sys.path.insert(0,str(NATIVE/'nxdk_build'))
from build_sample import short_posix
env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_NXDK_DIR=short_posix(ROOT/'vendor/nxdk'),EQOA_LINK_DIR=short_posix(HERE))
r=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',short_posix(HERE/'compile_target.sh')],env=env,capture_output=True,text=True,timeout=60)
(HERE/'target_compile.log').write_text(r.stdout+r.stderr,encoding='utf-8');r.check_returncode()
obj=HERE/'pss_packet.obj';assert struct.unpack_from('<H',obj.read_bytes())[0]==0x14c
report['target_object']={'machine':'I386','bytes':obj.stat().st_size,'sha256':sha(obj),'linked':False}
(HERE/'packet_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:report[k] for k in ('status','packets','bytes','pcm_frames','pcm_sha256','timings','target_object')},indent=2))
