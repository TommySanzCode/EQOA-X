"""Measure an offline xemu boot against the local disc's intro and soundtrack."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import wave

import numpy as np
from PIL import Image

ROOT=Path(__file__).resolve().parents[2]
PSS=ROOT/'extracted/movies/eqoa.pss'
SS2=ROOT/'reverse_engineering/native_prototype/front_end_fidelity/media_work/EQOA.audio.ss2'
SONG=ROOT/'reverse_engineering/native_prototype/frontend_iteration2/tests/ui_music_results/original_splash_music_model_24s.wav'
HZ=48000
METRICS='tick phase cycle copy wait queued submitted dma late render mix epoch elapsed pictures decode stage present movie_queue pcm empty cycle_max overdue end audio_start max_decode max_stage max_present max_delay movie_copy movie_wait correction'.split()


def check(f,sha):
    if hashlib.sha256(f.read_bytes()).hexdigest()!=sha:
        raise ValueError('Reference media does not match '+str(f))


def recording(run):
    with wave.open(str(run/'output.wav'),'rb') as w:
        if (w.getframerate(),w.getsampwidth(),w.getnchannels())!=(HZ,2,2):raise ValueError('Unexpected PCM format')
        return np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2)


def timeline(run):
    return [json.loads(line) for line in (run/'startup.jsonl').read_text().splitlines()]


def pcm_reference():
    check(SS2,'809873872d7423d7b9f9a5c619a916250cc3969bf3b461339264f92a50baac64')
    return np.fromfile(SS2,'<i2',offset=40).reshape(-1,2,256).transpose(0,2,1).reshape(-1,2)


def audio_segments(x):
    active=(x!=0).any(axis=1)
    a,b=np.where(np.diff(np.r_[True,active,True].astype(int))!=0)[0].reshape(-1,2).T
    return {'frames':len(x),'peak':int(np.max(np.abs(x.astype(np.int32)),initial=0)),
            'rms':round(float(np.sqrt(np.mean(x.astype(float)**2))),3) if x.size else 0,
            'silent_frames':int((~active).sum()),'longest_zero_ms':round(float(max(b-a,default=0)/48),3),
            'gaps_over_5ms':int(np.sum(b-a>240))}


def correlate(x,y):
    a=x.astype(float);b=y.astype(float)
    # Remove the DC component independently on each channel. Consecutive
    # fixed-point gain stages round toward negative infinity even near silence.
    a-=a.mean()
    b-=b.mean()
    # Only non-silent data is compared. A silent channel fails instead of producing NaN.
    den=np.sqrt((a*a).sum()*(b*b).sum())
    return round(float((a*b).sum()/den),7) if den else 0


def measure_pcm(pcm,rows):
    from scipy.signal import correlate as find
    ref=pcm_reference()
    start=rows[0]['wav_bytes']//4
    # First second of sustained music. Lock once and check the remaining 90+
    # seconds without moving, resampling, or matching separate blocks.
    lo=max(0,start-HZ)
    anchor=ref[HZ:2*HZ,0].astype(float)
    sample=pcm[lo:start+4*HZ,0].astype(float)
    shift=int(find(sample,anchor,mode='valid',method='fft').argmax()+lo-HZ)
    if shift<0 or shift+len(ref)>len(pcm): raise ValueError('Incomplete movie audio capture')
    target=pcm[shift:shift+len(ref)]
    scores=[]
    for t in range(1,94):
        block=slice(t*HZ,(t+1)*HZ)
        scores.extend(correlate(ref[block,i],target[block,i]) for i in (0,1))
    av=[round((r['wav_bytes']-44)/192-r['movie']*1001/30-shift/48,2)
        for r in rows if 30<=r['movie']<2870 and 'image' not in r]
    return {'offset_frames':shift,'source_frames':len(ref),
            'full_track_correlation':[correlate(ref[:,i],target[:,i]) for i in (0,1)],
            'lowest_second_correlation_1_94':min(scores),
            'body_1_94':audio_segments(target[HZ:94*HZ]),
            'coarse_audio_minus_picture_ms_p05_p50_p95':np.percentile(av,[5,50,95]).round(2).tolist() if av else []}


def compare_title(pcm,title):
    """Use the earlier nine-voice host render. This is a model of the PS2 song."""
    from scipy.signal import correlate as find
    check(SONG,'2f9eca35c71a38072de25223153c4a0b868c10af6dcf5842915f6c3d9a3e24a3')
    ref=np.fromfile(SONG,'<i2',offset=44).reshape(-1,2)
    start=sample_index(title[0])
    anchor=ref[3*HZ:6*HZ,0].astype(float)
    # Manual skip inputs can delay the next observer sample. Search once
    # across that reporting gap. Still compare both channels at one offset.
    lo=max(0,start-2*HZ)
    block=pcm[lo:start+7*HZ,0].astype(float)
    if len(block)<len(anchor):raise ValueError('Need at least 25 seconds of untouched title playback')
    n=int(find(block-block.mean(),anchor-anchor.mean(),mode='valid',method='fft').argmax())
    offset=lo+n-3*HZ
    if offset<0 or sample_index(title[-1])<offset+len(ref):
        raise ValueError('Leave the title idle at least 25 seconds before continuing')
    target=pcm[offset:offset+len(ref)]
    # Fixed alignment for both channels. Exclude the card prompt's initial sound.
    channels=[]
    for j in (0,1):
        a=target[HZ:,j];b=ref[HZ:,j]
        scores=[correlate(a[i:i+HZ],b[i:i+HZ]) for i in range(0,len(a),HZ)]
        channels.append(dict(correlation=correlate(a,b),lowest_second=min(scores),
                             relative_gain=round(float(np.std(a)/np.std(b)),6)))
    return dict(offset_frames=offset,seconds=23,channels=channels)


def convert(raw):
    # Independent FFmpeg MPEG-2 decode. Use the PS2 IPU integer range and
    # 4:2:0 chroma replication, avoiding changes from a host RGB matrix.
    pix=640*448
    data=np.frombuffer(raw,np.uint8).astype(np.int32)
    y=149*np.maximum(0,data[:pix].reshape(448,640)-16)//64
    u,v=(data[pix:].reshape(2,224,320)-128).repeat(2,axis=1).repeat(2,axis=2)
    rgb=np.stack([y+204*v//64,y+(-104*v)//64+(-50*u)//64,y+258*u//64],axis=2)
    return np.clip((rgb+1)//2,0,255).astype(np.int16)


def compare_images(run,rows):
    check(PSS,'0c79276f2aa9108d5bae2c97d5ddd4ff22c0889a797764287671d320105899ac')
    wanted={r['movie']-1:r for r in rows if r['movie']>8 and 'image' in r}
    if not wanted:return []
    # The observer increments after the hardware swap. During an unpaused
    # capture the next frame may already own scanout. Newer traces identify
    # the actual back-buffer by physical address, older ones can only bracket.
    def choices(n):
        if 'scanout_movie' in wanted[n]:return [wanted[n]['scanout_movie']-1]
        return [n,n+1] if n<2892 else [n]
    indices=sorted({k for n in wanted for k in choices(n)})
    select='+'.join('eq(n\\,%d)'%i for i in indices)
    proc=subprocess.run(['ffmpeg','-v','error','-nostdin','-threads','2','-i',str(PSS),'-map','0:v:0',
                         '-vf','select='+select,'-fps_mode','passthrough','-pix_fmt','yuv420p',
                         '-f','rawvideo','-'],stdout=subprocess.PIPE,check=True)
    stride=640*448*3//2
    if len(proc.stdout)!=stride*len(indices):raise ValueError('Wrong number of reference frames')
    results=[]
    for n in sorted(wanted):
        with Image.open(run/wanted[n]['image']) as img:
            output=np.array(img.convert('RGB'),dtype=np.int16)
        def difference(k):
            i=indices.index(k)
            orig=convert(proc.stdout[i*stride:(i+1)*stride])
            delta=np.abs(output[16:464]-orig)
            return float(delta.mean()),k,delta
        error,index,delta=min(difference(k) for k in choices(n))
        results.append({'index':index,'observed':n,'by_address':'scanout_movie' in wanted[n],
                        'capture':wanted[n]['image'],'mean_error':round(error,5),
                        'p999':int(np.percentile(delta,99.9)),'maximum':int(delta.max()),
                        'black_bars':not (output[:16].any() or output[464:].any())})
    return results


def sample_index(row):
    return max(0,(row['wav_bytes']-44)//4)


def first_interval(rows,name):
    """Do not include a different program or a later repeat of the same screen."""
    start=next((i for i,r in enumerate(rows) if r['phase']==name),len(rows))
    end=next((i for i in range(start,len(rows)) if rows[i]['phase']!=name),len(rows))
    return rows[start:end]


def browser_info(pcm,client,title):
    ready=[r for r in client if r.get('presented',0)>1 and r.get('scene')==1]
    # Starting a different music stream in character select intentionally
    # ends this title excerpt. A later return begins another interval.
    playing=[]
    for row in client:
        if row.get('sound',{}).get('active'):playing.append(row)
        elif playing:break
    restored=[r for r in playing if r['sound']['restored']]
    info={'samples':len(client),'menu_observations':len(ready)}
    if ready:
        info['loaded']=ready[0]['loaded']
        if 'controller' in ready[-1]:info['controller']=ready[-1]['controller']
        info['first_screen_s']=ready[0]['seconds']
        rates=[(b['presented']-a['presented'])/(b['seconds']-a['seconds']) for a,b in zip(ready,ready[1:])
               if 0<b['seconds']-a['seconds']<0.9]
        if rates:info['menu_fps_p05_p50_p95']=np.percentile(rates,[5,50,95]).round(2).tolist()
    if playing:
        first=playing[0]
        info['first_sound_s']=first['seconds']
        info['audio']=audio_segments(pcm[sample_index(first):sample_index(playing[-1])])
        info['dropped']=max(r['sound']['dropped'] for r in playing)
        if title:
            section=audio_segments(pcm[max(0,sample_index(title[-1])-HZ):sample_index(first)+HZ])
            info['switch_longest_zero_ms']=section['longest_zero_ms']
    if restored:
        s=restored[0]['sound']
        info['received_tick']=s['incoming']
        info['resumed_tick']=s['start']
        info['restored']=bool(s['received'] and s['start']==s['incoming'])
    return info


def measure(run,video):
    rows=timeline(run)
    pcm=recording(run)
    client=first_interval(rows,'client')
    title=first_interval(rows,'title')
    # A normal frontend shutdown after a menu action is expected only if
    # the client really started and presented its menu. Count all others.
    # Network Setup dispatches FRONT_SETUP without starting a Play
    # request. Confirm the selection and receipt of the launch audio page.
    def handed_off(r):
        play = r.get('requests') and r.get('status') == 0
        setup = (r.get('selected') == 1 and r.get('requests') == 0 and
                 r.get('status') == 0xffffffff and not r.get('options') and
                 not r.get('error') and any(c.get('sound',{}).get('restored') for c in client))
        return ((play or setup) and client and r['seconds'] < client[0]['seconds'] and
                any(c.get('scene') == 1 and c.get('presented') for c in client))
    intentional=[r for r in title if r.get('stopped') and handed_off(r)]
    result={'capture':run.name,'wav_sha256':hashlib.sha256((run/'output.wav').read_bytes()).hexdigest(),
            'phases':{},'missing':max(r.get('missing',0) for r in rows),
            'unsupported':max(r.get('unsupported',0) for r in rows),
            'intentional_exit_observations':len(intentional),
            'stopped':max((r.get('stopped',0) for r in rows if r not in intentional),default=0)}
    if client:result['browser']=browser_info(pcm,client,title)
    legal=first_interval(rows,'legal')
    agreement=first_interval(rows,'agreement')
    if legal and agreement:
        # Lossless steady-state RGB reference from the previous build's
        # unmodified logo renderer. Capture boot-9oerlulq, before caching.
        reference='e0f51951ebd43fd7139185ca2178458ad9fc17b03c2ee7454aaf0b557fe8bc61'
        matches=[]
        for row in legal:
            if 'image' in row:
                with Image.open(run/row['image']) as img:
                    if hashlib.sha256(img.convert('RGB').tobytes()).hexdigest()==reference:
                        matches.append(row['image'])
        result['cold_start']={'matching_logo':matches,'max_scroll':max(r['scroll'] for r in agreement),
                              'last_scroll':agreement[-1]['scroll'],'last_screen':rows[-1]['phase'],
                              'unchanged_choice':all(r.get('choice')==0 for r in agreement)}
    for name in ('controller','legal','agreement','movie','title','client'):
        items=first_interval(rows,name)
        if len(items)<2:continue
        a,b=items[0],items[-1]
        key='movie' if name=='movie' else 'frames'
        info={'seconds':round(b['seconds']-a['seconds'],3),
              'observed_fps':round((b[key]-a[key])/(b['seconds']-a['seconds']),3),
              'images':sum('image' in r for r in items),
              'audio':audio_segments(pcm[sample_index(a):sample_index(b)])}
        result['phases'][name]=info
    m=first_interval(rows,'movie')
    if title and 'music' in title[-1]:
        result['music']=title[-1]['music']
    if title and title[0].get('movie',0):
        top=title[0]
        result['movie']={k:top[k] for k in ('movie','visible','end')}
        if 'fields' in top:result['movie']['refresh_intervals']=top['fields']
        if 'deadlines' in top:result['movie']['targets']=top['deadlines']
        if 'metrics' in top:
            data=dict(zip(METRICS,top['metrics']))
            if data['correction']>=2**31:data['correction']-=2**32
            result['movie']['measurements']=data
            result['movie']['duration_fps']=round(1000*data['pictures']/max(1,data['elapsed']),4)
        logfile=run/'EQOA_RUN.TXT'
        if logfile.exists():
            txt=logfile.read_text(errors='replace')
            match=re.search('^MOVIE result=.*$',txt,re.M)
            if match:result['movie']['log']=match[0]
            reader=re.search(r'^DISC_QUEUE active=(\d+) calls=(\d+) waited=(\d+) max_ms=(\d+)',txt,re.M)
            if reader:
                result['movie']['reader']=dict(zip(('active','calls','waited','max_ms'),map(int,reader.groups())))
        if m and top['movie']==2893 and top['end']==0:
            result['soundtrack']=measure_pcm(pcm,m)
            if video:
                # A completed player clears the output before the title pad
                # check. Keep this post-roll observation separate, even if
                # the black picture also matches the movie's final image.
                post=[r for r in m if r.get('end')==0 and 'image' in r and
                      'scanout_movie' not in r and r.get('movie')==2893]
                result['post_roll_clears']=[r['image'] for r in post]
                result['scanout']=compare_images(run,[r for r in m if r not in post])
        # The music starts after the video player retires DMA and the pad settles.
        start=sample_index(top)+HZ
        # The recorder can see up to one sampling interval of the fade
        # after the last title update. Only measure live title frames here.
        live=[r for r in title if not r.get('stopped')]
        end=sample_index(live[-1] if live else title[-1])
        result['title_body']=audio_segments(pcm[start:end])
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('run',type=Path)
    p.add_argument('--video',action='store_true')
    p.add_argument('--require-complete',action='store_true')
    p.add_argument('--require-60',action='store_true',help='Check 60 Hz movie pacing and presentation accounting')
    p.add_argument('--require-delay',action='store_true',help='Require a complete delayed-read fixture with no producer starvation')
    p.add_argument('--require-skip',action='store_true',help='Require early movie exit and audible title playback')
    p.add_argument('--require-handoff',action='store_true')
    p.add_argument('--require-title',action='store_true',help='Leave the title idle for the 24 second reference')
    p.add_argument('--require-cold',action='store_true')
    a=p.parse_args()
    out=measure(a.run,a.video)
    if a.require_title:
        out['title_reference']=compare_title(recording(a.run),first_interval(timeline(a.run),'title'))
    (a.run/'intro-report.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps({k:v for k,v in out.items() if k not in ('phases','scanout','movie')},indent=1))
    shots=out.get('scanout',[])
    if shots:print('Frames compared',len(shots),'worst mean error',max(s['mean_error'] for s in shots))
    if a.require_cold:
        c=out.get('cold_start',{})
        info=out['phases'].get('agreement',{})
        if not (c.get('matching_logo') and c.get('unchanged_choice') and c['max_scroll']>0 and c['last_scroll']==0 and
                c['last_screen']=='agreement' and info.get('observed_fps',0)>20 and
                info.get('audio',{}).get('peak',0)>500 and not out['missing'] and
                not out['unsupported'] and not out['stopped']):
            raise SystemExit('Need steady logo, audible agreement scroll and return to top')
    if a.require_handoff:
        b=out.get('browser',{})
        if not (b.get('restored') and b.get('loaded') and b.get('menu_observations',0)>=5 and
                not b.get('dropped') and b['audio']['rms']>1 and not b['audio']['gaps_over_5ms']):
            raise SystemExit('No clean audio or confirmed title handoff to the browser')
    if a.require_title:
        if any(c['lowest_second']<.99 for c in out['title_reference']['channels']):
            raise SystemExit('Title music differs from the 24 second host reference')
    if a.require_skip:
        movie=out.get('movie',{})
        if not (movie.get('end')==1 and 8<movie['movie']<2893 and movie['visible']==movie['movie']-8
                and not out.get('stopped') and out['music']['active'] and out['title_body']['rms']>1
                and not out['title_body']['gaps_over_5ms']):
            raise SystemExit('No confirmed skip into a working title')
    if a.require_complete:
        audio=out.get('soundtrack',{})
        movie=out.get('movie',{})
        metrics=movie.get('measurements',{})
        if not (movie.get('movie')==2893 and movie.get('visible')==2885 and movie.get('end')==0
                and metrics.get('pcm')==audio.get('source_frames')==4633600
                and not out['missing'] and not out['unsupported'] and not out.get('music',{}).get('dropped')
                and not out['stopped'] and audio.get('lowest_second_correlation_1_94',0)>.99
                and min(audio['full_track_correlation'])>.999 and not audio['body_1_94']['gaps_over_5ms']
                and out['title_body']['rms']>1 and not out['title_body']['gaps_over_5ms']
                and len(shots)>=30 and all(s['by_address'] and s['black_bars'] and s['mean_error']<1 for s in shots)):
            raise SystemExit('Capture does not pass the intro checks')
    if a.require_60:
        movie=out.get('movie',{})
        s=movie.get('refresh_intervals',{})
        d=movie.get('targets',{})
        if not (s.get('total')==2885 and s['one']+s['two']+s['three']==2884 and not s['zero']
                and not s['four_plus'] and s['longest']<=3 and s['two']>=.99*2884
                and d.get('two',0)+d.get('one',0)+d.get('three',0)==2884):
            raise SystemExit('Need all visible frames, at least 99% with two refresh intervals and no long stalls')
        print('Refresh intervals',s,'targets',d)
    if a.require_delay:
        movie=out.get('movie',{})
        q=movie.get('reader',{})
        m=movie.get('measurements',{})
        print('Disc queue',q)
        # One empty queue at the very last frame is normal when the soundtrack ends.
        if not (q.get('active') and q['max_ms']>=840 and q['calls']>=1466 and not q['waited']
                and m.get('empty',2)<=1 and movie.get('targets',{}).get('missed')==0):
            raise SystemExit('No verified slow-read run or a frame missed its refresh')
