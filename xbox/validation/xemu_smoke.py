"""Check a specific local XBE in an offline, isolated 64 MiB xemu session."""
from __future__ import annotations

import argparse
import ctypes
import json
import math
from pathlib import Path
import re
import shutil
import struct
import sys
import tempfile
import time
import tomllib

HERE = Path(__file__).resolve().parent
PORT = HERE.parent
NATIVE = PORT.parent/'reverse_engineering/native_prototype'
OLD = NATIVE/'zone_walk_link'
sys.dont_write_bytecode = True
sys.path.insert(0, str(NATIVE/'xemu_test'))
import runner_observed_frt8 as harness


def require(value, message):
    if not value:
        raise ValueError(message)


class SessionInventory(harness.sdl_binding.Inventory):
    """Bind by newly attached XInput device, including when a physical pad occupies slot 0."""
    def owned(self,pad,alive=lambda:None):
        def identity(kind):
            fn = getattr(pad.lib,'vigem_target_get_'+kind)
            fn.argtypes = [ctypes.c_void_p]
            fn.restype = ctypes.c_uint16
            return fn(pad.target)
        vendor,product=identity('vid'),identity('pid')
        until = time.monotonic()+10
        previous = None
        while time.monotonic()<until:
            alive()
            devices = self.devices()
            new = [d for d in devices if d['id'] not in {old['id'] for old in self.before}]
            if len(new)==1 and all(old in devices for old in self.before):
                item = new[0]
                match = re.fullmatch(r'XInput#([0-3])',item['path'] or '')
                if match:
                    slot=int(match[1])
                    chosen=harness.sdl_binding.select_owned(self.before,devices,slot,vendor,product)
                    if chosen:
                        require(all(old['guid']!=item['guid'] and old['path']!=item['path']
                                    for old in self.before),'Ambiguous virtual pad identity')
                        now = time.monotonic()
                        if item!=previous:
                            previous,since=item,now
                        elif now-since>=.5:
                            return dict(owned=item,xinput_index=slot,driver_index=pad.user_index(),
                                        sdl_sha256=self.sha256,before_count=len(self.before),
                                        identified_by='Unique new SDL device, XInput path, GUID and target VID/PID')
                        time.sleep(.05)
                        continue
            previous = None
            time.sleep(.05)
        raise TimeoutError('No unique stable controller added')


def file_pin(xbe, linkmap):
    """Derive addresses from the current linker map and instruction bytes from XBE."""
    data = xbe.read_bytes()
    require(data[:4] == b'XBEH' and len(data) >= 0x178, 'XBE header')
    base = struct.unpack_from('<I',data,0x104)[0]
    count, addr = struct.unpack_from('<2I',data,0x11c)
    require(0 < count < 100 and base <= addr and addr-base+56*count <= len(data),
            'XBE section table')
    sections = [struct.unpack_from('<5I',data,addr-base+56*i) for i in range(count)]
    symbols = linkmap.read_text()
    def symbol(name):
        matches = re.findall(r'^\s*[\da-fA-F]+:[\da-fA-F]+\s+'+name+r'\s+([\da-fA-F]+)\b',
                             symbols,re.MULTILINE)
        require(len(matches)==1,'Missing or repeated '+name)
        return int(matches[0],16)
    pub = symbol('_rwl_publish')
    obs = symbol('_rwl_observer')
    require(any(flags&1 and start<=obs and obs+128<=start+size
                for flags,start,size,_,_ in sections),'Observer outside writable memory')
    guards = [offset+pub-start for flags,start,_,offset,length in sections
              if flags&4 and start<=pub and pub+32<=start+length]
    require(len(guards)==1 and guards[0]+32<=len(data),'Publication function outside text')
    code = data[guards[0]:guards[0]+32]
    require(len(set(code))>1, 'Unexpected publication code')
    return dict(schema=1,observer=obs,guard=dict(address=pub,bytes=code.hex()),
                xbe_sha256=harness.sha(xbe),map_sha256=harness.sha(linkmap))


def contains_xbe(iso, xbe):
    """Match the full XBE on a sector boundary without loading the entire disc."""
    content = xbe.read_bytes()
    with iso.open('rb') as f:
        while sector:=f.read(2048):
            if sector==content[:2048]:
                where = f.tell()
                if f.read(len(content)-2048)==content[2048:]:
                    return True
                f.seek(where)
    return False


def scenario(baseline, forward, enter):
    def step(name,**kwargs):
        return dict(name=name,capture=True,timeout=35,
                    reject_state=dict(failures=dict(gt=0)),**kwargs)
    def frames(n):
        return dict(counter='frames',count=n)
    def press(name,key,mode):
        return step(name,buttons=dict(names=[key],until=dict(mode=mode),minimum_seconds=.12,
                                     release_frames=frames(10),release_until=dict(mode=mode)))
    def stick(name,axes):
        return step(name,buttons=dict(axes=axes,hold_frames=frames(32),minimum_seconds=.6,
                                     release_frames=frames(9)))
    gate = dict(available=1,phase=2,frames=dict(ge=36),autopilot=0,pad_live=1)
    if not baseline:
        gate['mode'] = 0
    boot = step('world' if baseline else 'title',wait_state=gate)
    boot['timeout'] = 95
    steps = [boot]
    if not baseline:
        steps.append(press('world',enter,1))
    steps.extend([stick('walk',dict(ly=forward)),stick('orbit',dict(rx=24576))])
    if not baseline:
        steps.extend([press('map','back',2),press('return_world','back',1),
                      press('pause','start',3),press('resume','b',1)])
    harness.validate_steps(steps)
    return dict(name='live_controller_smoke',steps=steps)


def verify(run,baseline,forward):
    require(run['status']=='scenario_assertions_passed',run.get('error',run['status']))
    require(run['exit_code']==0 and run['termination']=='owned_emulator_quit','xemu exit')
    require(not run.get('controller_cleanup_error'),'Controller cleanup')
    for field in ('config_source_unchanged','source_eeprom_unchanged',
                  'source_hdd_unchanged','runtime_dependencies_unchanged'):
        require(run[field],field)
    frames={s['name']:s['capture'] for s in run['steps']}
    states={name:capture['state'] for name,capture in frames.items()}
    modes={'title':0,'world':1,'walk':1,'orbit':1,'map':2,'return_world':1,'pause':3,'resume':1}
    require(list(states)==(['world','walk','orbit'] if baseline else list(modes)),
            'Missing or unexpected captures')
    for name,s in states.items():
        if not baseline:
            require(s['mode']==modes[name],'Wrong mode '+name)
        require(s['phase']==2 and not s['failures'] and not s['autopilot'] and s['pad_live'],
                'Input / observer '+name)
        if name in ('world','walk','orbit'):
            require(s['drawn']>0,'Missing geometry '+name)
    a,b,c = [states[n] for n in ('world','walk','orbit')]
    displacement=math.dist(a['walker'][::2],b['walker'][::2])
    def relative(state):
        return [x-y for x,y in zip(state['camera'],state['walker'])]
    orbit=math.dist(relative(c),relative(b))
    require(displacement>.1,'No observed horizontal movement')
    delta_z=b['walker'][2]-a['walker'][2]
    # The port initially looks toward -Z. Legacy ZWL1 flips the SDL axis.
    negative_z=(forward>0)!=baseline
    require(delta_z<-.1 if negative_z else delta_z>.1,'Unexpected forward direction')
    require(orbit>.1,'No observed camera movement relative to player')
    require(len({frames[n]['raw_sha256'] for n in ('world','walk','orbit')})==3,
            'Unchanged world scanout')
    return dict(horizontal_travel=displacement,delta_z=delta_z,relative_camera_delta=orbit,
                states=states,images={k:v['sha256'] for k,v in frames.items()})


def execute(args):
    if args.baseline:
        xbe,disc,linkmap=OLD/'bin/default.xbe',OLD/'media_x/zwl1_a.iso',OLD/'main.map'
    else:
        xbe,disc,linkmap=args.xbe.resolve(),args.iso.resolve(),args.map.resolve()
    pin=file_pin(xbe,linkmap)
    require(contains_xbe(disc,xbe),'XISO does not contain the selected XBE')
    profile=json.loads((OLD/'media_y/profile.json').read_text())
    conf=tomllib.loads((OLD/'media_x/scenario.toml').read_text())
    require(conf['net']['enable'] is False and conf['sys']['mem_limit']=='64',
            'Expected offline and stock memory')
    files=conf['sys']['files']
    seed=(NATIVE/'xemu_media/candidates/frt8_b/initial_hdd.qcow2').resolve(strict=True)
    require(Path(files['hdd_path']).resolve()==seed,'Unexpected seed')
    for name in ('bootrom_path','flashrom_path','eeprom_path'):
        require(Path(files[name]).is_file(),'Missing local device file '+name)
    for name in ('exe','controller_sdl_dll'):
        require(Path(profile[name]).is_file(),'Missing local runtime '+name)
    forward=args.forward or (-32768 if args.baseline else 32767)
    steps = scenario(args.baseline,forward,args.enter)
    if args.check:
        print(json.dumps(dict(pin=pin,steps=[s['name'] for s in steps['steps']])))
        return
    parent = HERE/'runs'
    parent.mkdir(exist_ok=True)
    require(parent.resolve().parent==HERE,'Output directory must stay inside validation')
    out = Path(tempfile.mkdtemp(prefix='base_' if args.baseline else 'port_',dir=parent))
    print(out,flush=True)
    # Freeze the disc. Later recompiles cannot affect this run.
    frozen = out/'game.iso'
    shutil.copyfile(disc,frozen)
    require(contains_xbe(frozen,xbe) and pin['xbe_sha256']==harness.sha(xbe),'Changed build')
    files['dvd_path']=str(frozen)
    def save(name,value):
        path=out/name
        path.write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8')
        return path
    config=out/'source.toml'
    config.write_text(harness.toml_text(conf),encoding='utf-8')
    info=dict(exe=profile['exe'],config=str(config),owned_storage_root=str(seed.parent),
              dvd=str(frozen),snapshot=False,controller='vigem',
              controller_sdl_dll=profile['controller_sdl_dll'], adapter=str(HERE/'observer.py'),
              observer_pin=str(save('identity.json',pin)),
              provenance_files=[str(frozen),str(config),str(Path(__file__).resolve())])
    assets=save('profile.json',info)
    scene=save('scenario.json',steps)
    original = harness.sdl_binding.Inventory
    try:
        harness.sdl_binding.Inventory = SessionInventory
        result=harness.run(assets,scene,out/'guest',args.deadline)
    finally:
        harness.sdl_binding.Inventory = original
    proof=verify(result,args.baseline,forward)
    proof.update(status='passed',baseline=args.baseline,xbe=pin['xbe_sha256'],
                 iso=result['disc_sha256'],memory_mib=64,network=False,
                 enter_button=None if args.baseline else args.enter,ly=forward,rx=24576,
                 seconds=result['elapsed_seconds'],emulator=result['emulator_sha256'],
                 seed_unchanged=result['source_hdd_unchanged'],exit_code=result['exit_code'])
    save('proof.json',proof)
    print(json.dumps({key:v for key,v in proof.items() if key not in ('states','images')}))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iso',type=Path,default=PORT/'dist/Frontiers.iso')
    parser.add_argument('--xbe',type=Path,default=PORT/'dist/Frontiers/default.xbe')
    parser.add_argument('--map',type=Path,default=PORT/'build/main.map')
    parser.add_argument('--baseline',action='store_true',help='prior ZWL1 harness sanity check only')
    parser.add_argument('--forward',type=int,choices=(-32768,32767),
                        help='XInput LY (default +32767 up for port, -32768 down for legacy)')
    parser.add_argument('--enter',choices=('a','start'),default='a')
    parser.add_argument('--deadline',type=int,default=180)
    parser.add_argument('--check',action='store_true',help='verify inputs without opening xemu')
    execute(parser.parse_args())
