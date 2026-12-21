"""Passive NLC1 component-buffer reader for the existing owned xemu runner."""
from pathlib import Path
import hashlib,json,struct
from PIL import Image

DEPENDENCIES=[]
_pin=None
_ready=False
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def configure(path):
    global _pin,_ready
    pin=json.loads(Path(path).read_text())
    if pin.get('schema')!=1 or pin.get('build_id')!='CRS1-20260913-A':raise ValueError('Unreviewed NLC observer identity')
    if len(bytes.fromhex(pin['guard']['bytes']))!=32:raise ValueError('Missing compiled guard')
    for name,digest in pin['files'].items():
        if sha(name)!=digest:raise ValueError('Pinned NLC input changed: '+name)
    if len(pin['fixtures'])!=2:raise ValueError('Invalid expected fixture count')
    _pin=pin;_ready=False

def decode(data,pin):
    if len(data)!=320:raise ValueError('NLC observer must contain80 words')
    w=struct.unpack('<80I',data)
    if w[:3]!=(0x31535243,2,80) or w[4]!=2:raise ValueError('Uninitialized NLC generation')
    if w[3]&1:raise ValueError('NLC publication in progress')
    if w[5] not in (1,2,3) or w[6]>2:raise ValueError('Invalid NLC phase/count')
    if w[10:13]!=(640,480,2560) or (w[5]!=3 and any(w[13:16])):raise ValueError('Invalid NLC display/reserved fields')
    if w[5]==3 and (w[13]>len(pin['fixtures']) or (w[13]==0 and any(w[14:16]))):raise ValueError('Invalid NLC first failure fields')
    records=[]
    arena,arena_bytes=w[52:54]
    if w[54] not in(0,1,2) or bool(arena)!=(w[54]==1) or (w[54]==2 and w[5]!=3):raise ValueError('Invalid allocation status')
    expected_bytes=sum(f["bytes"]for f in pin["fixtures"])
    if arena_bytes and (arena_bytes!=expected_bytes or arena&3 or not 0x10000<=arena<arena+arena_bytes<=0x80000000):raise ValueError("Invalid owned output arena")
    if bool(arena)!=bool(arena_bytes):raise ValueError("Incomplete arena ownership")
    cursor=arena
    if w[5]==2:
        if w[6]!=len(pin['fixtures']):raise ValueError('Completed NLC count differs from pin')
        for i in range(w[6]):
            index,status,address,size=w[16+i*4:20+i*4]
            expected=pin['fixtures'][i]
            if index!=i or size!=expected['bytes'] or not size:raise ValueError('NLC fixture layout differs')
            if not arena or address!=cursor or address+size>arena+arena_bytes:raise ValueError('NLC output differs from owned arena')
            cursor+=size
            records.append(dict(index=index,status=status,address=address,bytes=size))
        if sum(r['bytes'] for r in records)!=w[8] or w[8]>32*1024*1024:raise ValueError('NLC aggregate length differs')
        if w[7]<sum(r['status']!=0 for r in records):raise ValueError('NLC failure count omits failed fixtures')
    elif w[6] or w[8]:raise ValueError('Unfinished NLC report has published outputs')
    if any(w[16+w[6]*4:52]) or any(w[55:]):raise ValueError('Unused NLC slots are not zero')
    return dict(phase=w[5],count=w[6],failures=w[7],bytes=w[8],sequence=w[3],
        first_failed_fixture=w[13],failure_input_words=w[14],failure_output_words=w[15],framebuffer=w[9],records=records,arena=arena,arena_bytes=arena_bytes,allocation_status=w[54],available=1,stopped=int(w[5]==3))

def read(q,address,size,path):
    q.execute('memsave',dict(val=address,size=size,filename=str(path.resolve())))
    data=path.read_bytes()
    if len(data)!=size:raise ValueError('Incomplete NLC debugger read')
    return data

def state(q):
    global _ready
    if _pin is None:raise ValueError('NLC adapter is not configured')
    path=Path(q.transcript).parent/'crs_observer.memory.bin'
    try:
        guard=read(q,_pin['guard']['address'],32,path)
    except Exception as error:
        if not _ready and 'Invalid addr' in str(error):return dict(available=0,phase=0,count=0,failures=0,stopped=0)
        raise
    if guard!=bytes.fromhex(_pin['guard']['bytes']):
        if _ready:raise ValueError('NLC initialized code guard changed')
        return dict(available=0,phase=0,count=0,failures=0,stopped=0)
    for _ in range(4):
        try:
            first=read(q,_pin['observer_address'],320,path)
            second=read(q,_pin['observer_address'],320,path)
        except Exception as error:
            # The loader can map the code section before the observer's data
            # section. Once a valid publication was seen this is always fatal.
            if not _ready and 'Invalid addr' in str(error):
                return dict(available=0,phase=0,count=0,failures=0,stopped=0)
            raise
        if first!=second:continue
        try:result=decode(first,_pin)
        except ValueError as error:
            if str(error)=='NLC publication in progress':continue
            if not _ready and str(error)=='Uninitialized NLC generation':continue
            raise
        _ready=True;return result
    return dict(available=0,phase=0,count=0,failures=0,stopped=0)

def capture(q,path):
    path=Path(path);current=state(q)
    if current.get('phase')!=2:raise ValueError('NLC capture requested before completion')
    # The diagnostic owns a static HAL framebuffer; fixture buffers are captured
    # independenlcy below and are the actual comparison evidence.
    address=current['framebuffer']
    if not 0x80000000<=address<=0x84000000-640*480*4:raise ValueError('Invalid HAL framebuffer span')
    raw=read(q,address,640*480*4,path.with_suffix('.memory.bin'))
    Image.frombytes('RGB',(640,480),raw,'raw','BGRX').save(path)
    return dict(path=str(path),bytes=len(raw),sha256=sha(path),diagnostic_screen_only=True)

def assert_frame(q,path,spec):
    if spec!={'kind':'all_component_buffers'}:raise ValueError('Unreviewed NLC assertion')
    current=state(q)
    if current.get('phase')!=2:return dict(match=False,reason='not ready')
    if current['failures']:raise ValueError('Native component reported failures')
    path=Path(path);path.mkdir(parents=False,exist_ok=False);rows=[];first_failure=None
    for record,expected in zip(current['records'],_pin['fixtures']):
        destination=path/(f"fixture_{record['index']:02d}.bin")
        actual=read(q,record['address'],record['bytes'],destination)
        host=Path(expected['path']).read_bytes()
        if len(host)!=expected['bytes'] or hashlib.sha256(host).hexdigest()!=expected['sha256']:
            raise ValueError('Pinned host expected bytes changed')
        same=actual==host
        if not same and first_failure is None:
            offset=next(i for i,(a,b)in enumerate(zip(actual,host))if a!=b)
            begin=offset//4*4;end=min(begin+4,len(host));case=offset//4
            ap=path/'first_failure_actual.bin';ep=path/'first_failure_expected.bin'
            ap.write_bytes(actual[begin:end]);ep.write_bytes(host[begin:end])
            first_failure=dict(fixture=record['index'],name=expected['name'],record_id=case,record_begin=begin,record_bytes=end-begin,first_different_byte=offset,actual_byte=actual[offset],expected_byte=host[offset],actual_record=str(ap),expected_record=str(ep),expected_full_buffer=expected['path'],actual_full_buffer=str(destination))
            (path/'first_failure.json').write_text(json.dumps(first_failure,indent=2)+'\n')
        rows.append(dict(index=record['index'],name=expected['name'],bytes=len(actual),match=same,
            sha256=hashlib.sha256(actual).hexdigest(),expected_sha256=expected['sha256'],path=str(destination)))
        if expected.get('format')=='RGBA640x448':
            Image.frombytes('RGBA',(640,448),actual).save(destination.with_suffix('.png'))
    after=state(q)
    if current!=after:raise ValueError('NLC immutable results changed during capture')
    report=dict(match=all(r['match'] for r in rows),fixtures=rows,first_failure=first_failure,bytes_compared=sum(r['bytes'] for r in rows),
        scope='Actual native table and 135,428 sine/cosine cases compared with original-instruction outputs. Table bytes are an original-derived runtime resource; no complete interface or PS2 runtime/timing claim.')
    path.with_suffix('.json').write_text(json.dumps(report,indent=2)+'\n')
    if not report['match']:raise AssertionError('Immutable NLC component bytes differ from host; evidence preserved')
    return report
