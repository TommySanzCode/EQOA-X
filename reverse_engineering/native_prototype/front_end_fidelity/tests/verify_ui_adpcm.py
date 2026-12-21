"""Build authored C++11 decoder, verify full effects and compare trusted FFmpeg."""
from pathlib import Path
import collections,hashlib,json,math,os,struct,subprocess
HERE=Path(__file__).resolve().parent
FRONT=HERE.parent
ROOT=HERE.parents[2]
MEDIA=FRONT/'media_work'
OUT=HERE/'ui_adpcm_results'
COMPILER=Path('C:/msys64/mingw64/bin/g++.exe')
FFMPEG=Path('C:/ffmpeg/bin/ffmpeg.exe')
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def write(path,data):path.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
def run(args,**kw):return subprocess.run(args,creationflags=subprocess.CREATE_NO_WINDOW,**kw)
def media_pins():
    manifest=json.loads((MEDIA/'media_manifest.json').read_text(encoding='utf-8'));pins={}
    for name,record in manifest['outputs'].items():
        path=FRONT/name;assert sha(path)==record['sha256'],name;pins[name]=sha(path)
    return pins
def reference(header,bank,coefficients):
    rid,channels,blocks,rate,gain,pan,trim=struct.unpack('<Iiiiffi',header)
    assert channels==1
    history=[0.0,0.0];out=[];peak=0.0
    for block in range(1,blocks-trim):
        chunk=bank[block*16:block*16+16];predictor,shift=chunk[0]>>4,chunk[0]&15
        first,second=coefficients[2*predictor:2*predictor+2]
        for value in chunk[2:]:
            for nibble in (value&15,value>>4):
                residual=((nibble if nibble<8 else nibble-16)*4096)>>shift
                filtered=float(residual)+history[0]*first
                filtered=filtered+history[1]*second
                history=[filtered,history[0]];peak=max(peak,abs(filtered))
                integer=max(-2147483648,min(2147483647,math.trunc(filtered+0.5)))
                bits=integer&0xffff;out.append(bits if bits<0x8000 else bits-0x10000)
    return struct.pack('<'+'h'*len(out),*out),peak
def main():
    OUT.mkdir(exist_ok=True);before=media_pins()
    source=json.loads((HERE/'ui_adpcm_source.json').read_text(encoding='utf-8'))
    coeff=struct.unpack('<10d',(ROOT/'module_research/recovered_AUT/SUPPORT.REL').read_bytes()[0x1070d8:0x107128])
    assert list(coeff)==source['table']['values']
    env=dict(os.environ);env['PATH']=str(COMPILER.parent)+os.pathsep+env.get('PATH','')
    exe=OUT/'ui_adpcm_test.exe'
    cmd=[str(COMPILER),'-std=c++11','-O2','-Wall','-Wextra','-Werror','-fno-fast-math','-ffp-contract=off','-static','-Wl,--no-insert-timestamp',
        str(HERE/'ui_adpcm_test.cpp'),str(FRONT/'native/ui_adpcm.cpp'),'-o',str(exe)]
    built=run(cmd,env=env,text=True,capture_output=True,timeout=120)
    (OUT/'build.log').write_text(built.stdout+built.stderr,encoding='utf-8');assert built.returncode==0,built.stderr
    checked=run([str(exe)],text=True,capture_output=True,timeout=20);assert checked.returncode==0,checked.stderr
    units=json.loads(checked.stdout)
    assets=json.loads((MEDIA/'ui_sound_assets.json').read_text(encoding='utf-8'))['sounds'];comparisons=[]
    for asset in assets:
        name=asset['name'];header=MEDIA/(name+'.header.bin');bank=MEDIA/(name+'.adpcm')
        pcm=OUT/(name+'.source_fallback.pcm');flags=OUT/(name+'.flags.bin')
        result=run([str(exe),str(header),str(bank),str(pcm),str(flags)],text=True,capture_output=True,timeout=20)
        assert result.returncode==0,result.stderr;record=json.loads(result.stdout)
        original=bank.read_bytes();expected,peak=reference(header.read_bytes(),original,coeff)
        assert pcm.read_bytes()==expected,name+' independent binary64 transcription'
        assert flags.read_bytes()==original[1::16],name+' complete original flags'
        assert record['sample_rate']==asset['sample_rate'] and record['pcm_samples']==asset['source_pcm_frames']
        vag=OUT/(name+'.probe.vag')
        vag.write_bytes(b'VAGp'+struct.pack('>IIII',0x20,0,len(original),asset['sample_rate'])+bytes(12)+name.encode()[:16].ljust(16,b'\0')+original)
        ffcommand=[str(FFMPEG),'-hide_banner','-v','error','-i',str(vag),'-c:a','pcm_s16le','-f','s16le','pipe:1']
        ff=run(ffcommand,capture_output=True,timeout=30);assert ff.returncode==0,ff.stderr.decode()
        assert len(ff.stdout)==asset['blocks_per_channel']*28*2,(name,len(ff.stdout))
        # Match the source mono consumer's first-block/trailing-block exclusion.
        fftrim=ff.stdout[56:56+len(expected)]
        (OUT/(name+'.ffmpeg_reference.pcm')).write_bytes(fftrim)
        a=struct.unpack('<'+'h'*(len(expected)//2),expected);b=struct.unpack('<'+'h'*(len(fftrim)//2),fftrim)
        delta=[x-y for x,y in zip(a,b)];different=[i for i,d in enumerate(delta) if d]
        comparisons.append({'sound':name,'resource_hex':asset['resource_hex'],'sample_rate':asset['sample_rate'],'pcm_samples':len(a),
            'original_header_sha256':sha(header),'original_adpcm_sha256':sha(bank),'flags_sha256':sha(flags),
            'original_flag_counts':dict(collections.Counter(original[1::16])),'source_fallback_sha256':sha(pcm),
            'python_source_transcription_exact':True,'maximum_unrounded_history_magnitude':peak,
            'ffmpeg_command':ffcommand,'ffmpeg_pcm_sha256':hashlib.sha256(fftrim).hexdigest(),
            'ffmpeg_equal_samples':len(a)-len(different),'ffmpeg_different_samples':len(different),
            'ffmpeg_maximum_absolute_difference':max(map(abs,delta),default=0),
            'ffmpeg_rms_difference':math.sqrt(sum(d*d for d in delta)/len(delta)),
            'first_differences':[{'sample':i,'source':a[i],'ffmpeg':b[i]} for i in different[:12]],
            'interpretation':'Difference is reported, never used to replace source software semantics. Neither decoder establishes SPU playback parity.'})
    assert before==media_pins(),'Frozen media changed'
    report={'status':'passed_source_fallback_checks','scope':'Portable C++11 original CPU fallback only; actual PS2 path uploads ADPCM to SPU and remains unverified',
        'build_command':cmd,'compiler_sha256':sha(COMPILER),'executable_sha256':sha(exe),'ffmpeg_sha256':sha(FFMPEG),
        'sources':{str(path.relative_to(FRONT)):sha(path) for path in (FRONT/'native/ui_adpcm.hpp',FRONT/'native/ui_adpcm.cpp',HERE/'ui_adpcm_test.cpp',HERE/'verify_ui_adpcm.py',HERE/'ui_adpcm_source.py')},
        'unit_checks':units,'effects':comparisons,'total_pcm_samples':sum(c['pcm_samples'] for c in comparisons),
        'total_ffmpeg_different_samples':sum(c['ffmpeg_different_samples'] for c in comparisons),
        'frozen_media_files_preserved':len(before),'frozen_media_pins':before,'target_executed':False,'emulator_executed':False,'original_code_executed':False}
    write(HERE/'ui_adpcm_verification.json',report)
    print(json.dumps({'status':report['status'],'units':units,'effects':[{'sound':c['sound'],'samples':c['pcm_samples'],'ffmpeg_differences':c['ffmpeg_different_samples'],'max_difference':c['ffmpeg_maximum_absolute_difference']} for c in comparisons],
        'total_pcm_samples':report['total_pcm_samples'],'frozen_media_files_preserved':len(before)},indent=2))
if __name__=='__main__':main()
