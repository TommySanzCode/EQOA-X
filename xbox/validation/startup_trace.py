"""Record audio from our private xemu, read-only frontend counters and active scanout."""
import json, re, struct, time
from pathlib import Path
from PIL import Image
from audio_capture import WavCapture

PHASES=('legal','agreement','movie','title','controller')

class TraceAudio(WavCapture):
    """Give transient Windows readers a moment to release the atomic report.

    Only retry the local metadata save. Reissuing the QMP command would
    start or stop a second recording and change the measurement.
    """
    def _save(self):
        for attempt in range(50):
            try:
                return super()._save()
            except PermissionError:
                if attempt == 49:
                    raise
                time.sleep(.02)


class StartupTrace:
    def __init__(self,qmp,out,symbols):
        self.out=out
        self.qmp=qmp
        self.sample=0
        self.next_image=0
        self.names='magic version size sequence build phase frames presented draws missing unsupported selected options page memory scroll choice notice storage loaded saved movie visible end log stage error stopped requests boundary status session'.split()
        client=symbols.with_name('client.map')
        symbols=symbols.read_text()
        def address(label,table=symbols):
            hit=re.search(r'\s_'+label+r'\s+([0-9a-fA-F]+)\s',table)
            return int(hit.group(1),16) if hit else None
        table=client.read_text() if client.exists() else ''
        self.game=address('frontiers_stage',table)
        self.game_audio=address('frontiers_audio',table)
        self.game_input=address('frontiers_input',table)
        self.game_cost=address('frontiers_cost',table)
        self.render_profile=address('render_profile',table)
        self.pacing=address('render_pacing',table)
        self.actor_probe=address('actor_probe',table)
        self.paired_actor=address('paired_actor',table)
        self.paired_times=address('paired_times',table)
        self.world_trial=address('world_trial',table)
        self.swarm_probe=address('swarm_probe',table)
        self.refresh_probe=address('refresh_probe',table)
        self.material_trace=address('material_trace',table)
        self.refresh_storage=address('refresh_storage',table)
        self.meta_trial=address('meta_trial',table)
        self.disk_trial=address('disk_trial',table)
        self.flip=address('render_flip',table)
        self.pose_summary=address('pose_summary',table)
        self.posed_counts=address('posed_counts',table)
        self.buffers3={}
        if self.render_profile:
            for key in 'FBAddr back_index vbl_counter BackBufferbReady BackBufferNxt BackBufferNxtVBL BackBufferIndex'.split():
                self.buffers3[key]=address('pb_'+key,table)
            if not all(self.buffers3.values()):self.buffers3={}
        # Exported by the local test recording build only.
        self.render_sample=address('field_sample',table)
        self.survey=address('zone_survey',table)
        self.inspection=address('inspection_pixels',table)
        self.turn_picture=address('turn_picture',table)
        self.detail_pointer=address('detail_picture',table)
        self.detail=False
        self.turn_seen=0
        self.last_scene=0
        self.intervals=address('frame_intervals',table)
        self.last_complete=0
        self.last_media=0
        self.trace_size=None
        self.owner=address('eqoa_test_observer')
        if not self.owner and not self.game:raise ValueError('Missing Xbox symbols')
        self.metrics=address('frontiers_startup')
        self.buffers=address('frontiers_buffers')
        self.fields=address('frontiers_fields')
        self.deadlines=address('frontiers_deadlines')
        self.grid=address('frontiers_picture_grid')
        self.picture_time=address('frontiers_picture_time')
        self.grid_bytes=0
        self.previous=None
        self.temp=out/'current.tmp'
        self.wav=TraceAudio(qmp,out/'output.wav',out,maximum_seconds=900)
        self.wav.start()
        self.events=(out/'startup.jsonl').open('x',encoding='ascii')
        self.start=self.wav.started

    def read(self,offset,size,physical=False):
        self.qmp.execute('pmemsave' if physical else 'memsave',
                         {'val':offset,'size':size,'filename':str(self.temp)})
        data=self.temp.read_bytes()
        if len(data)!=size:raise ValueError('Incomplete capture')
        return data

    def read_turn(self,row):
        # The private diagnostic stores one complete frame per turn.
        # Its two revision counters guard against a torn guest-memory read.
        index,stamp=struct.unpack('<2I',self.read(self.turn_picture,8))
        if not 0<index<=56 or index<=self.turn_seen:return
        size=640*480*4+12
        record=self.read(self.turn_picture,size)
        if (index,stamp)!=struct.unpack_from('<2I',record) or index!=struct.unpack_from('<I',record,size-4)[0]:return
        step=(25,25,6,25,25,25,25,12,25,25,34,18,25,22)[(index-1)//4] if self.detail else 25
        if stamp!=20+(index-1)*40+step:raise ValueError('Unexpected audit turn')
        name=f'detail-{stamp-20:04d}.png' if self.detail else f'step-{index-1:02d}.png'
        path=self.out/name
        Image.frombytes('RGB',(640,480),record[8:-4],'raw','BGRX',2560).save(path)
        self.turn_seen=index
        row['turn_picture']=path.name

    def read_scene(self,row):
        signature,size,serial,n,world,tick=struct.unpack('<6I',self.read(self.render_sample,24))
        if signature!=0x31464358 or not 16000<size<32768 or not 1<=n<=64 or world>6:
            return
        if serial==self.last_scene:return
        data=self.read(self.render_sample,size)
        if serial!=struct.unpack_from('<I',data,8)[0] or serial!=struct.unpack_from('<I',data,size-4)[0]:
            return
        self.last_scene=serial
        name=f'field-{serial:04}.bin'
        (self.out/name).write_bytes(data)
        row['sample']=dict(scene=name,actors=n,world=world,tick=tick)

    def read_intervals(self,row):
        # The writer commits a row only after all its counters have been stored.
        # Include complete rows only, and never step past this poll's presentation.
        if self.trace_size is None:
            magic,capacity,width,end=struct.unpack('<4I',self.read(self.intervals,16))
            if (magic,capacity)!=(0x31544658,128) or width not in (27,29,42,48):return
            self.trace_size=16+capacity*width*4+(4+1024*28 if width in (29,42,48) else 0)
        data=self.read(self.intervals,self.trace_size)
        magic,capacity,width,end=struct.unpack_from('<4I',data)
        if (magic,capacity)!=(0x31544658,128) or width not in (27,29,42,48):return
        if self.trace_size!=16+capacity*width*4+(4+1024*28 if width in (29,42,48) else 0):return
        first=max(self.last_complete+1,end-capacity+1)
        if first>self.last_complete+1:row['interval_loss']=first-self.last_complete-1
        names='frame scene tick ms free_kib reads bytes read_ms gpu_ms errors net walk music sky world actors fx wait hud flip texture_loads texture_bytes batches triangles actors_drawn scenery_drawn vertices vblank_ms command_ms vblanks shows held3 held4 ready deferred missed guards retries slot_conflict scan_conflict anim_reuses anim_bytes page_eligible page_reused gap_vertices queue_drains vertex_banks scenery_kib'.split()
        batch=[]
        for seq in range(first,min(row['presented'],end)+1):
            values=struct.unpack_from('<%dI'%width,data,16+width*4*((seq-1)%capacity))
            if values[0]!=seq:break
            batch.append(dict(zip(names,values)))
            self.last_complete=seq
        row['intervals']=batch
        if width==27:return
        base=16+width*4*capacity
        newest=struct.unpack_from('<I',data,base)[0]
        if newest-self.last_media>1024:
            row['media_loss']=newest-self.last_media-1024
            self.last_media=newest-1024
        reads=[]
        for serial in range(self.last_media+1,newest+1):
            fields=struct.unpack_from('<7I',data,base+4+28*((serial-1)%1024))
            if fields[0]!=serial or fields[1]>self.last_complete:break
            reads.append(fields)
            self.last_media=serial
        if reads:row['media']=reads

    def observe(self):
        now=time.monotonic()-self.start
        if now<self.sample:return
        self.wav.check_deadline()
        self.sample=now+.31
        row={'seconds':round(now,3),'phase':'firmware'}
        try:
            if self.game:
                state=struct.unpack('<26I',self.read(self.game,104))
                if state[0]==0x58424546 and state[1]:
                    row.update(phase='client',stage=state[1],loaded=state[3],frames=state[4],presented=state[5],scene=state[6])
                    if self.render_sample and state[6]==5:self.read_scene(row)
                    if self.intervals:self.read_intervals(row)
                    if self.refresh_storage:
                        ptr=struct.unpack('<I',self.read(self.refresh_storage,4))[0]
                        if ptr:
                            # memsave uses guest virtual addresses, independent of installed RAM.
                            if ptr&4095 or not 0x10000<=ptr<=0x80000000-692256:raise ValueError('Unexpected test pointer')
                            self.refresh_probe=ptr
                            self.refresh_storage=None
                    if self.detail_pointer:
                        ptr=struct.unpack('<I',self.read(self.detail_pointer,4))[0]
                        if ptr:
                            if ptr&4095 or not 0x10000<=ptr<=0x80000000-1228812:raise ValueError('Unexpected picture pointer')
                            self.turn_picture,self.detail_pointer,self.detail=ptr,None,True
                    if self.turn_picture:self.read_turn(row)
                    if self.refresh_probe:
                        magic,n,stride,done=struct.unpack('<4I',self.read(self.refresh_probe,16))
                        if magic==0x31504652 and n==2240 and stride in (100,132,140,172,176,180,192):
                            row['refresh']=[done,n]
                            if done==n:
                                if self.material_trace:
                                    file=self.out/'material-trace.bin'
                                    file.write_bytes(self.read(self.material_trace,16+192*52*4))
                                result=self.out/'refresh.bin'
                                tmp=result.with_suffix('.part')
                                tmp.write_bytes(self.read(self.refresh_probe,32+n*stride+16*(16384 if stride>=176 else 8192)))
                                tmp.replace(result)
                                self.refresh_probe=None
                    if self.disk_trial:
                        magic,n,stride,done=struct.unpack('<4I',self.read(self.disk_trial,16))
                        if magic==0x31545344 and n==448 and stride==52:
                            row['storage']=[done,n]
                            if done==n:
                                result=self.out/'storage.bin'
                                tmp=result.with_suffix('.part')
                                tmp.write_bytes(self.read(self.disk_trial,16+n*stride))
                                tmp.replace(result)
                                self.disk_trial=None
                    if self.meta_trial:
                        magic,n,stride,done=struct.unpack('<4I',self.read(self.meta_trial,16))
                        if magic==0x31414D58 and n==448 and stride==52:
                            row['metacost']=[done,n]
                            if done==n:
                                result=self.out/'metacost.bin'
                                tmp=result.with_suffix('.part')
                                tmp.write_bytes(self.read(self.meta_trial,16+n*stride))
                                tmp.replace(result)
                                self.meta_trial=None
                    if self.survey:
                        magic,n,stride,done=struct.unpack('<4I',self.read(self.survey,16))
                        if magic==0x31535658 and 0<n<=4096 and stride in (92,100):
                            row['survey']=[done,n]
                            if done==n:
                                result=self.out/'survey.bin'
                                tmp=result.with_suffix('.part')
                                tmp.write_bytes(self.read(self.survey,16+n*stride))
                                tmp.replace(result)
                                self.survey=None
                    if state[8]==0x32534650:
                        names='net walk music sky world actors fx wait hud flip texture_loads texture_bytes batches triangles actors_drawn scenery_drawn vertices'.split()
                        row['timing']=dict(zip(names,state[9:]))
                    if self.game_cost:
                        c=struct.unpack('<9I',self.read(self.game_cost,36))
                        if c[0]==0x31545343:
                            row['cost']=dict(zip('reads bytes read_ms gpu_ms errors video_kib free_kib frame'.split(),c[1:]))
                    if self.posed_counts:
                        work=struct.unpack('<4I',self.read(self.posed_counts,16))
                        if work[0]==0x31564358:
                            row['skin']=dict(zip('calculated reused reserved'.split(),work[1:]))
                    if self.pose_summary:
                        p=struct.unpack('<5I',self.read(self.pose_summary,20))
                        if p[0]==0x314f5058:
                            row['poses']=dict(zip('requests matches bones reused'.split(),p[1:]))
                    if self.flip:
                        p=struct.unpack('<12I',self.read(self.flip,48))
                        if p[0] in (0x314c4658,0x324c4658):
                            fields='starts busy_start busy_end back front prior last blank'
                            if p[0]==0x324c4658:fields+=' guarded requeued in_world'
                            row['flip']=dict(zip(fields.split(),p[1:]))
                    if self.render_profile:
                        p=struct.unpack('<20I',self.read(self.render_profile,80))
                        if p[0]==0x31504658:
                            fields='cached new near rejected static local world figures sky wraps padding materials cache_ms light_ms draw_ms world_ms actor_ms begin_ms transfers'
                            row['profile']=dict(zip(fields.split(),p[1:]))
                    if self.swarm_probe:
                        t=struct.unpack('<10I',self.read(self.swarm_probe,40))
                        if t[0]==0x31525753:
                            row['swarm']=dict(zip('camera mode steps model requested reads batches quads overflow'.split(),t[1:]))
                    if self.world_trial:
                        t=struct.unpack('<65I',self.read(self.world_trial,260))
                        if t[0]==0x31544c57:
                            row['world_trial']=[t[1+i*16:17+i*16] for i in range(4)]
                    if self.paired_times:
                        t=struct.unpack('<9I',self.read(self.paired_times,36))
                        if t[0]==0x31544641:
                            row['paired_times']=dict(zip('cf cg ifr igr af ag mf mg'.split(),t[1:]))
                    if self.paired_actor:
                        t=struct.unpack('<10I',self.read(self.paired_actor,40))
                        if t[0]==0x31525041:
                            row['paired_actor']=dict(zip('nf ng tf tg vf vg animated identical placed'.split(),t[1:]))
                    if self.actor_probe:
                        t=struct.unpack('<25I',self.read(self.actor_probe,100))
                        if t[0]==0x31435041:
                            fields='frames players update_ms play_ms sound_ms skeleton_ms models bounds_ms bind_miss bind_vertices layout_miss layout_indices direct_ms direct_vertices point_vertices unshared_vertices draws material_ms index_ms fallback_vertices hidden caster_ms model_ms lit_copy_ms'
                            row['actor_costs']=dict(zip(fields.split(),t[1:]))
                    if self.pacing:
                        t=struct.unpack('<18I',self.read(self.pacing,72))
                        if t[0]==0x31434d54:
                            fields='frames vbl jump acquire clear setup cachedlight cachedsubmit actors overlay finish vbl_calls padding wraps statics locals materials'
                            row['pacing']=dict(zip(fields.split(),t[1:]))
                    if self.game_audio:
                        a=struct.unpack('<12I',self.read(self.game_audio,48))
                        if a[0]==0x31445541:
                            row['sound']=dict(zip('calls active ticks loops dropped bgm received incoming restored start stereo'.split(),a[1:]))
                    if self.game_input:
                        pad=struct.unpack('<6I',self.read(self.game_input,24))
                        if pad[0]==0x31444150:
                            row['controller']=dict(zip('ready attached removed elapsed frames'.split(),pad[1:]))
            raw=struct.unpack('<32I',self.read(self.owner,128)) if self.owner and row['phase']!='client' else ()
            if raw[:3]==(0x414f5145,1,32) and raw[5]<len(PHASES):
                if raw[3]&1:return
                row.update(dict(zip(self.names[3:],raw[3:])))
                row['phase']=PHASES[raw[5]]
                if self.metrics:
                    values=struct.unpack('<32I',self.read(self.metrics,128))
                    if values[0]==0x42544D31:row['metrics']=values[1:]
                if self.buffers and row['phase']=='title':
                    music=struct.unpack('<4I',self.read(self.buffers+32,16))
                    row['music']=dict(zip(('active','loops','ticks','dropped'),music))
                    if self.fields:
                        holds=struct.unpack('<8I',self.read(self.fields,32))
                        row['fields']=dict(zip('total last longest zero one two three four_plus'.split(),holds))
                    if self.deadlines:
                        targets=struct.unpack('<8I',self.read(self.deadlines,32))
                        row['deadlines']=dict(zip('one two three late_one late_two late_three missed missed_two'.split(),targets))
                    if self.grid and row.get('visible')==2885:
                        if self.picture_time and self.grid_bytes==0:
                            (self.out/'picture-time.bin').write_bytes(self.read(self.picture_time,2885*10*4))
                        remaining=2885*(4+32*14*3)-self.grid_bytes
                        if remaining:
                            block=self.read(self.grid+self.grid_bytes,min(remaining,128*1024))
                            with (self.out/'picture-grid.bin').open('ab') as f:f.write(block)
                            self.grid_bytes+=len(block)
                        row['grid_bytes']=self.grid_bytes
        except Exception as error:
            row['state_error']=str(error)[:120]
        key=(row['phase'],row.get('options'),row.get('page'),row.get('selected'))
        # Firmware may still own tiled memory and change video mode while starting the XBE.
        # Renderer-owned 3D surfaces can race live Vulkan readback in xemu.
        # Read client counters here and take its pictures only with the
        # paused, requested capture path in console_run. The intro and
        # frontend use software scanout and support live frame comparison.
        safe=key[0] not in ('firmware','client')
        if safe and (key!=self.previous or now>=self.next_image):
            try:
                def offset():return int.from_bytes(self.read(0xfd600800,4,True),'little')
                start=offset() & 0x03ffffff
                if 0<start<=64*1024*1024-640*480*4:
                    raw=self.read(start,640*480*4,True)
                    if self.buffers and row['phase']=='movie':
                        b=struct.unpack('<8I',self.read(self.buffers,32))
                        for item in range(min(3,b[1])):
                            k=2+((b[1]-1-item)%3)*2
                            if b[k]==start:
                                if b[k+1]:row['scanout_movie']=b[k+1]
                                break
                    if start==(offset() & 0x03ffffff):
                        file='display-%07d.png'%int(now*1000)
                        Image.frombytes('RGB',(640,480),raw,'raw','BGRX',2560).save(self.out/file,compress_level=1)
                        row['image']=file
                        self.previous=key
                        self.next_image=now+(1.9 if key[0]=='movie' else 1.8 if key[0]=='title' else 2.8)
            except Exception as error:row['capture_error']=str(error)[:120]
        row['wav_bytes']=self.wav.path.stat().st_size if self.wav.path.exists() else 0
        self.events.write(json.dumps(row,separators=(',',':'))+'\n')
        self.events.flush()
        self.last_client_scene=row.get('scene')

    def close(self):
        try:self.wav.finish()
        finally:
            self.events.close()
            self.temp.unlink(missing_ok=True)
