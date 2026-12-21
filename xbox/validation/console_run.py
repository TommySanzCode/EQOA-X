"""Boot a packaged Xbox disc on an isolated 64 MiB xemu profile. No keyboard hooks.
Control only our own virtual gamepad. Use only the isolated host via xemu's user NAT.
"""
import argparse,contextlib,hashlib,json,os,re,shutil,socket,struct,subprocess,sys,tempfile,time,tomllib
from pathlib import Path
from PIL import Image
from host_run import directory
from xemu_smoke import SessionInventory,harness,OLD,NATIVE,PORT

def save(file,value):
    p=file.with_suffix('.pending')
    p.write_text(json.dumps(value,indent=2))
    for i in range(50):
        try:os.replace(p,file);return
        except PermissionError:
            if i==49:raise
            time.sleep(.02)

def capture_inspection(qmp,path,location):
    """Read the private still-camera fixture's finished colour buffer, with the CPU running."""
    tmp=path.with_suffix('.scanout')
    size=640*480*4+12
    if not 0x10000<=location<=64*1024*1024-size:raise ValueError('Bad inspection address')
    try:
        for _ in range(40):
            qmp.execute('memsave',{'val':location,'size':size,'filename':str(tmp)})
            raw=tmp.read_bytes()
            if len(raw)!=size:raise ValueError('Incomplete camera frame')
            first,scene=struct.unpack_from('<2I',raw)
            if first and first==struct.unpack_from('<I',raw,size-4)[0] and scene>=20:
                pixels=raw[8:-4]
                Image.frombytes('RGB',(640,480),pixels,'raw','BGRX',2560).save(path)
                save(path.with_suffix('.json'),dict(inspection=scene,frame=first,
                    raw_sha256=hashlib.sha256(pixels).hexdigest()))
                return
            time.sleep(.006)
        raise TimeoutError('No complete inspection frame')
    finally:
        tmp.unlink(missing_ok=True)

def capture(qmp,path,stage=0,slots=None):
    """Read PCRTC-selected 640x480 BGRX scanout on our own 64 MiB guest."""
    tmp=path.with_suffix('.scanout')
    def read(offset,n):
        qmp.execute('pmemsave',{'val':offset,'size':n,'filename':str(tmp)})
        raw=tmp.read_bytes()
        if len(raw)!=n:raise ValueError('Incomplete scanout')
        return raw
    observed={}
    try:
        registers=qmp.execute('human-monitor-command',{'command-line':'info registers'})
        observed=dict(re.findall(r'\b(EIP|ESP|EBP|CR2|EFL)=([a-fA-F0-9]+)',registers))
    except Exception as ex:observed['unavailable']=str(ex)
    qmp.execute('stop')
    try:
        if stage:
            try:
                qmp.execute('memsave',{'val':stage,'size':104,'filename':str(tmp)})
                b=tmp.read_bytes()
                if b[:4]==b'FEBX':
                    observed['stage']=[int.from_bytes(b[t:t+4],'little') for t in range(4,32,4)]
                    frame=observed['stage'][-1]
                    if b[32:36]==b'PFS2':
                        names='net walk music sky world actors fx wait hud flip texture_loads texture_bytes batches triangles actors_drawn scenery_drawn vertices'
                        observed['timing']=dict(zip(names.split(),struct.unpack_from('<17I',b,36)))
                    if 0x100000<=frame<=0x3000000:
                        qmp.execute('memsave',{'val':frame,'size':400,'filename':str(tmp)})
                        x=tmp.read_bytes()
                        floats=struct.unpack_from('<21f',x,192)
                        counters=struct.unpack_from('<8I',x,276)
                        observed['view']=dict(camera=floats[0:3],forward=floats[3:6],walker=floats[6:9],
                            heading=floats[9],projection=floats[10:12],floor=floats[19],
                            frame=counters[0],supported=counters[1],steps=counters[2:4],
                            failures=counters[4],gait=counters[5],portrait=counters[6],
                            flags=struct.unpack_from('<I',x,332)[0],
                            move=struct.unpack_from('<3I',x,360),profile=struct.unpack_from('<7I',x,372))
                        if 0x11000<=counters[7]<0x300000:
                            qmp.execute('memsave',{'val':counters[7],'size':100,'filename':str(tmp)})
                            observed['view']['boundary']=tmp.read_bytes().split(b'\0')[0].decode('ascii','replace')
                else:observed['stage']='no title signature'
            except Exception:observed['stage']='not mapped'
        if observed.get('CR2') not in (None,'00000000') and 'ESP' in observed:
            # Keep only candidate addresses in our homebrew app text, not stack contents.
            esp=int(observed['ESP'],16)
            stack_words={}
            for i in range(4):
                address=(esp&~4095)+4096*i
                if not 0xd0000000<=address<0xe0000000:break
                try:qmp.execute('memsave',{'val':address,'size':4096,'filename':str(tmp)})
                except Exception:break
                buf=tmp.read_bytes()
                for j in range(0,len(buf),4):
                    if address+j<esp:continue
                    addr=int.from_bytes(buf[j:j+4],'little')
                    if 0x11000<=addr<=0x170000 or addr in (0xc0000005,0xc0000094,0xc00000fd):
                        stack_words[hex(address+j-esp)]=hex(addr)
            observed['return_candidates']=stack_words
        offset=int.from_bytes(read(0xfd600800,4),'little')
        if slots:
            # A private profiling build has a map of the pbkit swap chain.
            # Sample those fields with the guest stopped at the same instant.
            lo,hi=min(slots.values()),max(slots.values())+12
            if 0x10000<=lo<hi and hi-lo<=4096:
                qmp.execute('memsave',{'val':lo,'size':hi-lo,'filename':str(tmp)})
                b=tmp.read_bytes()
                swap={}
                for key,loc in slots.items():
                    if key in ('FBAddr','BackBufferbReady','BackBufferIndex'):
                        swap[key]=list(struct.unpack_from('<3I',b,loc-lo))
                    else:swap[key]=struct.unpack_from('<I',b,loc-lo)[0]
                swap['FBAddr']=[v&0x03ffffff for v in swap['FBAddr']]
                if offset in swap['FBAddr']:
                    swap['displayed']=swap['FBAddr'].index(offset)
                    observed['swap']=swap
        size=640*480*4
        if offset<=0 or offset+size>64*1024*1024:raise ValueError(f'No 64 MiB scanout at {offset:x}')
        raw=read(offset,size)
    finally:
        qmp.execute('cont')
        tmp.unlink(missing_ok=True)
    Image.frombytes('RGB',(640,480),raw,'raw','BGRX',2560).save(path)
    save(path.with_suffix('.json'),dict(scanout=hex(offset),cpu=observed,raw_sha256=hashlib.sha256(raw).hexdigest()))

def capture_running(qmp,path):
    """Read the displayed surface without suspending a network game.

    The render and flip are asynchronous. Discard samples which straddle
    an observed change of display address. Use the offline inspection
    fixture instead for deterministic pixel comparisons.
    """
    tmp=path.with_suffix('.scanout')
    def read(offset,size):
        qmp.execute('pmemsave',{'val':offset,'size':size,'filename':str(tmp)})
        data=tmp.read_bytes()
        if len(data)!=size:raise ValueError('Incomplete live scanout')
        return data
    def address():
        return int.from_bytes(read(0xfd600800,4),'little')
    try:
        size=640*480*4
        for attempt in range(12):
            at=address()
            if at<=0 or at+size>64*1024*1024:raise ValueError('Invalid live scanout')
            raw=read(at,size)
            if address()==at:
                Image.frombytes('RGB',(640,480),raw,'raw','BGRX',2560).save(path)
                save(path.with_suffix('.json'),dict(scanout=hex(at),running=True,
                     attempts=attempt+1,raw_sha256=hashlib.sha256(raw).hexdigest()))
                return
        raise RuntimeError('Display changed during each live scanout')
    finally:
        tmp.unlink(missing_ok=True)

def boot(root,disc,tag,existing=False,second=False,startup_map=None,running_scanout=False,pause_at_roster=False):
    if pause_at_roster and (not startup_map or disc.suffix.lower()!='.qcow2' or tag!='pad04'):
        raise ValueError('Use the roster pause only on a mapped private client layer')
    offline=root==Path(__file__).resolve().parent/'runs/boot-focus'
    layered_boot=offline and disc.stem.startswith('launch') and disc.suffix.lower()=='.qcow2'
    if disc.suffix.lower()=='.qcow2':
        if disc.parent!=root:raise ValueError('Place private layers alongside their verified base')
        if layered_boot:
            import boot_layer
            boot_layer.validate(disc.stem,startup_map)
        elif offline:
            import fixture_layer
            fixture_layer.verify(disc.stem)
        else:
            import session_layer
            session_layer.verify(root,disc.stem,startup_map)
    if offline:
        if running_scanout:raise ValueError('Use the offline inspection capture for replay tests')
        if not startup_map:raise ValueError('Offline runs require a map')
        root.mkdir(parents=True,exist_ok=True)
    else:
        directory(root)
        if startup_map and disc.parent!=root:raise ValueError('Use an isolated local test image')
    if not re.fullmatch('[a-z0-9_-]+',tag):raise ValueError('bad tag')
    run=root/tag
    run.mkdir(exist_ok=existing)
    active=run/'active.pid'
    if active.exists():raise RuntimeError('Session already active')
    profile=json.loads((OLD/'media_y/profile.json').read_text())
    cfg=tomllib.loads((OLD/'media_x/scenario.toml').read_text())
    f=cfg['sys']['files']
    seed=(NATIVE/'xemu_media/candidates/frt8_b/initial_hdd.qcow2').resolve(strict=True)
    if Path(f['hdd_path']).resolve()!=seed or cfg['sys']['mem_limit']!='64':raise ValueError('Unexpected seed')
    if not existing:
        if layered_boot:boot_layer.cold_disk(run/'hdd.qcow2',seed)
        else:shutil.copyfile(seed,run/'hdd.qcow2')
        shutil.copyfile(f['eeprom_path'],run/'eeprom.bin')
    f.update(hdd_path=str(run/'hdd.qcow2'),eeprom_path=str(run/'eeprom.bin'),dvd_path=str(disc))
    cfg['net']={'enable':not offline}
    cfg['input'].update(auto_bind=False,background_input_capture=True)
    out=Path(tempfile.mkdtemp(prefix='boot-',dir=run))
    data=dict(disc=disc.name,sha256=harness.sha(disc),stock_ram=64,tag=tag,status='loading',capture=out.name)
    pack_file=root/(disc.stem+'-pack.json')
    if pack_file.is_file():
        info=json.loads(pack_file.read_text())
        if info['disc']==data['sha256']:data['stage']=info.get('stage',0)
    if startup_map and not offline and (not pack_file.is_file() or info.get('disc')!=data['sha256'] or
                                        info.get('invite')!='10.0.2.2:30744'):
        raise ValueError('Local recording requires an image verified by client_disc.py')
    save(run/'status.json',data)
    with contextlib.ExitStack() as stack:
        inventory=SessionInventory(profile['controller_sdl_dll'])
        try:
            if second:
                from second_pad import SecondPad
                pad=SecondPad()
            else:pad=harness.VirtualPad()
            stack.callback(pad.close)
            binding=pad.identify(inventory) if second else inventory.owned(pad)
        finally:inventory.close()
        cfg['input']['bindings']={'port1_driver':'usb-xbox-gamepad','port1':binding['owned']['guid'],
                                  'port2':'','port3':'','port4':''}
        config=out/'isolated.toml'
        config.write_text(harness.toml_text(cfg),encoding='utf-8')
        sock=stack.enter_context(socket.socket())
        sock.bind(('127.0.0.1',0));sock.listen(1);sock.settimeout(.2)
        log=stack.enter_context((out/'emulator.log').open('xb'))
        cmd=[profile['exe'],'-config_path',str(config),'-qmp',f'tcp:127.0.0.1:{sock.getsockname()[1]},server=off',
            '-serial',f'file:{out/"serial.log"}','-dvd_path',str(disc)]
        startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=0
        child=subprocess.Popen(cmd,cwd=out,env={**os.environ,**harness.sdl_binding.HINTS},startupinfo=startup,
                               stdout=log,stderr=subprocess.STDOUT)
        qmp=None
        trace=None
        try:
            data.update(pid=child.pid,status='initializing')
            active.write_text(str(child.pid));save(run/'status.json',data)
            print(out,'xemu',child.pid,flush=True)
            limit=time.monotonic()+50
            while time.monotonic()<limit and child.poll() is None:
                try:connection,_=sock.accept()
                except socket.timeout:continue
                qmp=harness.QMP.from_socket(connection,timeout=14,transcript=out/'qmp.jsonl')
                break
            if qmp is None:raise RuntimeError(f'xemu failed to start ({child.poll()})')
            sock.close()
            data.update(version=qmp.greeting,status='running')
            save(run/'status.json',data)
            deadline=time.monotonic()+3600
            if startup_map:
                from startup_trace import StartupTrace
                trace=StartupTrace(qmp,out,startup_map)
                deadline=trace.start+880
            inactive=time.monotonic()+900
            while child.poll() is None and time.monotonic()<min(deadline,inactive):
                if trace:trace.observe()
                path=run/'press.json'
                if not path.exists():time.sleep(.05);continue
                # A file scanner may briefly hold an atomically published
                # request. Consume it exactly once before delivering input.
                for attempt in range(60):
                    try:
                        req=json.loads(path.read_text())
                        path.unlink()
                        break
                    except PermissionError:
                        if attempt==59:raise
                        time.sleep(.025)
                if req.get('quit'):break
                inactive=time.monotonic()+900
                result=dict(seq=req['seq'])
                try:
                    for step in req.get('inputs',[]):
                        # Stop automatic input before the first character selection.
                        # The tester can continue with the same live guest and pad.
                        if pause_at_roster and getattr(trace,'last_client_scene',None)==3:
                            pause_at_roster=False
                            if req.get('observe_route'):break
                        hold,gap=step.get('hold',.145),step.get('gap',.145)
                        if not 0<=hold<=35 or not 0<=gap<=45:raise ValueError('invalid time')
                        if step.get('replug'):
                            if second or not startup_map:raise ValueError('Only the isolated first virtual pad may reconnect')
                            pad.close()
                            time.sleep(max(1,hold))
                            check=SessionInventory(profile['controller_sdl_dll'])
                            try:
                                pad=harness.VirtualPad()
                                stack.callback(pad.close)
                                replacement=check.owned(pad)
                                if replacement['owned']['guid']!=binding['owned']['guid']:
                                    raise RuntimeError('Replacement virtual pad did not match our original binding')
                            finally:check.close()
                            time.sleep(gap)
                            continue
                        def interval(duration):
                            if not trace or not req.get('observe_route'):
                                time.sleep(duration)
                                return
                            end=time.monotonic()+duration
                            while time.monotonic()<end:
                                trace.observe()
                                time.sleep(max(0,min(.045,end-time.monotonic())))
                        pad.set(step.get('buttons',[]),**step.get('axes',{}))
                        interval(hold);pad.set(());interval(gap)
                    if req.get('observe_route'):
                        result.update(image=None)
                    else:
                        path=out/(str(req['seq'])+'.png')
                        if running_scanout:
                            capture_running(qmp,path)
                        elif offline and trace and trace.inspection:
                            capture_inspection(qmp,path,trace.inspection)
                        else:
                            capture(qmp,path,data.get('stage',0),trace.buffers3 if trace and offline else None)
                        result.update(image=str(path))
                except Exception as e:result.update(error=str(e))
                finally:pad.set(())
                save(run/(str(req['seq'])+'.frame.json'),result)
            if child.poll() is not None:raise RuntimeError('Emulator closed before quit')
        finally:
            if trace:
                try:
                    trace.close()
                    data['audio']='finalized'
                except Exception as ex:
                    data['audio_error']=str(ex)
            if qmp is not None:
                with contextlib.suppress(Exception):qmp.execute('quit')
                with contextlib.suppress(Exception):qmp.close()
            try:child.wait(timeout=12)
            except subprocess.TimeoutExpired:
                child.terminate();child.wait(timeout=10)
            data.update(status='closed',returncode=child.returncode)
            active.unlink(missing_ok=True)
            save(run/'status.json',data)
            save(out/'status.json',data)

def request(root,tag,sequence,*,observe_route=False):
    run=root/tag;seq=time.time_ns()
    if not (run/'active.pid').exists():raise RuntimeError('Not active')
    if (run/'press.json').exists():raise RuntimeError('Previous request still pending')
    data=dict(seq=seq,inputs=sequence,observe_route=observe_route) if sequence is not None else dict(quit=True)
    save(run/'press.json',data)
    if sequence is None:return
    result=run/(str(seq)+'.frame.json')
    until=time.monotonic()+150
    while time.monotonic()<until and (run/'active.pid').exists():
        if result.exists():
            try:frame=json.loads(result.read_text())
            except PermissionError:
                time.sleep(.05)
                continue
            if frame.get('seq')==seq:
                if frame.get('error'):raise RuntimeError(frame['error'])
                return frame['image']
        time.sleep(.05)
    raise TimeoutError('no screenshot')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('tag')
    p.add_argument('action',choices=['boot','resume','input','quit'])
    p.add_argument('--alternate-pad',action='store_true')
    p.add_argument('--pause-at-roster',action='store_true',help='End the first automated controller sequence when the roster appears')
    p.add_argument('--running-scanout',action='store_true',help='Read private session images without stopping the VM')
    p.add_argument('--startup-map',type=Path,help='Record boot using the matching map in the offline or private local test profile')
    p.add_argument('--iso',type=Path,default=PORT/'dist/playtests/Build-01/EQOA-Frontiers.iso')
    a=p.parse_args()
    root=a.root.resolve()
    if a.action in ('boot','resume'):boot(root,a.iso.resolve(strict=True),a.tag,a.action=='resume',a.alternate_pad,a.startup_map,a.running_scanout,a.pause_at_roster)
    elif a.action=='quit':request(root,a.tag,None)
    else:print(request(root,a.tag,json.load(sys.stdin)))
