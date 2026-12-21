"""Passive RWL1 observer: reads the published state block, snapshot table and framebuffer; no guest-memory writes."""
from pathlib import Path
import hashlib,json,struct
from PIL import Image
DEPENDENCIES=[]
_pin=None
_ready=False
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def configure(path):
    global _pin,_ready
    pin=json.loads(Path(path).read_text())
    if pin.get('schema')!=1 or pin.get('build_id')!='ZWL1-20260914-D' or pin.get('snapshot_bytes')!=840 or pin.get('snapshot_count')!=8:raise ValueError('Unreviewed RWL observer identity')
    if len(bytes.fromhex(pin['guard']['bytes']))!=32:raise ValueError('Missing compiled RWL guard')
    for p,d in pin['files'].items():
        if sha(p)!=d:raise ValueError('Pinned RWL input changed: '+p)
    _pin=pin;_ready=False
def signed(w):return w-(1<<32) if w&0x80000000 else w
def decode(data,pin):
    if len(data)!=128:raise ValueError('RWL observer length')
    w=struct.unpack('<32I',data)
    if w[:3]!=(0x314c5752,1,32):raise ValueError('Uninitialized RWL generation')
    if w[3]&1:raise ValueError('RWL publication in progress')
    if w[4]not in(1,2,3) or w[13:16]!=(640,480,2560):raise ValueError('Invalid RWL publication')
    if w[4]==2 and(not w[8] or w[8]&15 or w[9]!=pin['arena_bytes'] or not w[10] or w[11]!=pin['snapshot_bytes']*pin['snapshot_count'] or w[30]!=pin['snapshot_bytes']):raise ValueError('Invalid RWL arena/snapshot publication')
    if w[16]>pin['snapshot_count']:raise ValueError('RWL snapshot count')
    return dict(available=1,phase=w[4],failures=w[5],frames=w[6],autopilot_step=w[7],arena=w[8],arena_bytes=w[9],snapshots=w[10],snapshot_bytes=w[11],framebuffer=w[12],
        snapshots_done=w[16],autopilot=w[17],pad_live=w[18],walker_x256=signed(w[19]),walker_y256=signed(w[20]),walker_z256=signed(w[21]),camera_x256=signed(w[22]),camera_y256=signed(w[23]),camera_z256=signed(w[24]),
        drawn=w[25],clipped=w[26],dropped=w[27],supported=w[28],boundary=w[29],gamepad=w[31],sequence=w[3],stopped=int(w[4]==3),count=1 if w[4]==2 else 0)
def read(q,address,size,path):
    q.execute('memsave',dict(val=address,size=size,filename=str(path.resolve())));data=path.read_bytes()
    if len(data)!=size:raise ValueError('Incomplete RWL debugger read')
    return data
def state(q):
    global _ready
    if _pin is None:raise ValueError('RWL not configured')
    path=Path(q.transcript).parent/'rwl_observer.memory.bin'
    empty=dict(available=0,phase=0,count=0,failures=0,stopped=0,frames=0,snapshots_done=0)
    try:guard=read(q,_pin['guard']['address'],32,path)
    except Exception as error:
        if not _ready and 'Invalid addr' in str(error):return empty
        raise
    if guard!=bytes.fromhex(_pin['guard']['bytes']):
        if _ready:raise ValueError('RWL code guard changed')
        return empty
    for _ in range(6):
        try:first=read(q,_pin['observer_address'],128,path);second=read(q,_pin['observer_address'],128,path)
        except Exception as error:
            if not _ready and 'Invalid addr' in str(error):return empty
            raise
        if first!=second:continue
        try:result=decode(first,_pin)
        except ValueError as error:
            if str(error)=='RWL publication in progress' or(not _ready and str(error)=='Uninitialized RWL generation'):continue
            raise
        _ready=True;return result
    return empty
def capture(q,path):
    path=Path(path);s=state(q)
    if s.get('phase')!=2:
        # Boot diagnostic: before the render loop publishes, read the HAL framebuffer the nxdk debug console draws into
        # (the address XVideoGetFB() returned in every earlier run of this harness) so a loader or startup message is visible.
        raw=read(q,0x83EC0000,640*480*4,path.with_suffix('.memory.bin'));Image.frombytes('RGB',(640,480),raw,'raw','BGRX').save(path)
        return dict(path=str(path),bytes=len(raw),sha256=sha(path),phase=s.get('phase'),boot_diagnostic_hal_framebuffer=True,diagnostic_screen_only=True)
    a=s['framebuffer']
    if not 0x80000000<=a<=0x84000000-640*480*4:raise ValueError('Invalid RWL HAL framebuffer')
    raw=read(q,a,640*480*4,path.with_suffix('.memory.bin'));Image.frombytes('RGB',(640,480),raw,'raw','BGRX').save(path)
    return dict(path=str(path),bytes=len(raw),sha256=sha(path),frames=s['frames'],autopilot_step=s['autopilot_step'],walker=[s['walker_x256']/256,s['walker_y256']/256,s['walker_z256']/256],
        camera=[s['camera_x256']/256,s['camera_y256']/256,s['camera_z256']/256],drawn=s['drawn'],clipped=s['clipped'],dropped=s['dropped'],diagnostic_screen_only=True)
def assert_frame(q,path,spec):
    if spec!={'kind':'autopilot_snapshots'}:raise ValueError('Unreviewed RWL assertion')
    s=state(q)
    if s.get('phase')!=2 or s['snapshots_done']!=_pin['snapshot_count']:return dict(match=False,reason='snapshots incomplete')
    path=Path(path);path.mkdir(parents=False,exist_ok=False);destination=path/'actual.bin';actual=read(q,s['snapshots'],s['snapshot_bytes'],destination)
    expected=Path(_pin['expected']['path']).read_bytes()
    if len(expected)!=s['snapshot_bytes'] or hashlib.sha256(expected).hexdigest()!=_pin['expected']['sha256']:raise ValueError('Pinned RWL expected bytes changed')
    same=actual==expected;failure=None
    if not same:
        offset=next(i for i,(a,b)in enumerate(zip(actual,expected))if a!=b);record=offset//840;word=(offset%840)//4
        (path/'first_failure_actual.bin').write_bytes(actual[record*840:(record+1)*840]);(path/'first_failure_expected.bin').write_bytes(expected[record*840:(record+1)*840])
        failure=dict(snapshot=record,byte=offset,record_word=word);(path/'first_failure.json').write_text(json.dumps(failure,indent=2)+'\n')
    if state(q)['snapshots_done']!=s['snapshots_done']:raise ValueError('RWL snapshot table changed during read')
    result=dict(match=same,bytes_compared=len(actual),sha256=hashlib.sha256(actual).hexdigest(),expected_sha256=_pin['expected']['sha256'],path=str(destination),guest_address=s['snapshots'],first_failure=failure,
        scope='Actual target autopilot snapshots (walk words, camera blocks, runtime, view origin/direction, original view/projection words) versus the host run; authored pad script and services, no rendered-pixel or PS2 parity.')
    path.with_suffix('.json').write_text(json.dumps(result,indent=2)+'\n')
    if not same:raise AssertionError('RWL target snapshots differ; raw evidence preserved')
    return result
