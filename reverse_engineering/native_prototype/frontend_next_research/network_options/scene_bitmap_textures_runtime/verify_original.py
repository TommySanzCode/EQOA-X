"""Complete retained first frame: original instructions, independent upload memory, declared scalar pixels."""
from pathlib import Path
import hashlib,json,re,struct
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
probe=json.loads((HERE/'original_probe.json').read_text());native=json.loads((HERE/'verification.json').read_text());assert native['status']=='passed';pins=dict(probe['source_pins']);pins.update(native['source_pins']);rows=[]
for p in(Path(__file__),HERE/'original_probe.json',HERE/'verification.json',HERE/'derive_probe.py',HERE/'probe_derivation.json'):pins[str(p)]=sha(p)
table=b''.join(struct.pack('<I',int(v,16))for v in re.findall(r'0x([0-9a-fA-F]{8})',(BASE/'core_resources_native/original_table.inc').read_text()));assert len(table)==65540
gs=(BASE/'packet_texture_render_native/reference/GSTables.cpp').read_text()
def lookup(name,rows,cols):
 values=list(map(int,re.findall(r'\b\d+\b',gs.split(name,1)[1].split('=',1)[1].split(';',1)[0])));assert len(values)==rows*cols;return[values[i*cols:(i+1)*cols]for i in range(rows)]
blocks=lookup('_blockTable32',4,8);columns=lookup('columnTable32',8,8)
icons_path=BASE/'scene_bitmap_runtime_native/host/common_icons.rgba';icons=icons_path.read_bytes();pins[str(icons_path)]=sha(icons_path)
for name in('JAPANESE','EUROPEAN'):
 source=BASE/'scene_event_runtime_native/host'/f'events_{name}.bin';seed=source.read_bytes();h0=struct.unpack_from('<16I',seed);used=h0[6];row=next(r for r in probe['results']if r['font']==name);initial_cache=struct.pack('<4I',*row['initial_cache'])
 initial=seed[68:68+3068]+bytes(12)+seed[68+3068:68+3068+used]+struct.pack('<4I',0x6000000,0x6000010,0x6000010,511)+struct.pack('<I',0x70000000)+bytes(8188)+table+struct.pack('<I',1)+initial_cache+struct.pack('<4f',1,1,1,1)
 reference=HERE/f'probe_{name}.bin';want=reference.read_bytes();p=HERE/'host'/f'bitmap_{name}.bin';b=p.read_bytes();assert struct.unpack_from('<8I',b)==(0x31585442,1,h0[2],h0[3],used,73,50,2)
 stride=48+len(initial);assert stride==1053712;before=b[32:32+stride];after=b[32+stride:32+2*stride];assert len(b)==7580056
 assert struct.unpack_from('<12I',before)==(0,0,0,0,0,0,0,0,0,used,0,0) and before[48:]==initial
 assert len(after[48:])==len(want)
 if after[48:]!=want:raise AssertionError(('Raw original state differs',name,next(i for i,(x,y)in enumerate(zip(after[48:],want))if x!=y)))
 assert struct.unpack_from('<12I',after)==(0,0,0,0,0,0,0,0,50,used,0,0)
 at=32+2*stride
 observations=[('primitive',8,(0,0,16,0,0,16,0,15)),('button',4,(0,0,6,0)),('pane',8,(0,0,26,0,0,0,0,0)),('mesh',6,(0,0,224,420,8992,0)),('layout',8,(0,0,2,2,0,0x154684,0x4010580,0)),('paint',8,(0,0,6,0,0,0,2,0)),('text',4,(2,2,0,0x1005a0)),('bitmap',8,(0,0,2,32,16,32,0,0)),('bitmap_draw',4,(0,0,12,0)),('bitmap_upload',4,(0,0,16,0)),('render',24,(0,0,25,52,1372,550,536,286720,0,0x6c00,0x7200,0x808080,2,800,0,3200,0,800,0,400,400,0,0,0))]
 for label,n,expected in observations:
  actual=struct.unpack_from(f'<{n}I',b,at);assert actual==expected,(label,actual,expected);at+=n*4
 assert at==2107800;pixels=b[at:at+1146880];at+=1146880
 expected_pixels=b''.join(bytes((v,v,v,110))*640 for y in range(448)for v in[(((96*448-64*y)//448)*110)//128]);assert pixels==expected_pixels
 # Interpret only source-proved upload packets. Texture writes follow the
 # independently pinned GS page/block tables, not native address32 output.
 arena=want[3080:3080+used];queue=want[3080+used+16:3080+used+16+8192]
 def word(address,n=4):assert 0x4000000<=address<=0x4000000+used-n;return int.from_bytes(arena[address-0x4000000:address-0x4000000+n],'little')
 vram=bytearray(4194304);bits=bytearray(131072);uploads=[];gif=0;image_left=0;image_done=0;registers={}
 for qi in range(0,len(queue),16):
  tag,address=struct.unpack_from('<2I',queue,qi)
  if tag==0x70000000:break
  assert tag==0x50000000
  cursor=address
  for _ in range(2048):
   h=word(cursor);count=h&65535
   if h==0x60000000:assert not gif and not image_left;break
   if h>>28==1:
    for ai in range(count):
     a=cursor+16+ai*16;value,reg=word(a,8),word(a+8,8)
     if gif:registers[reg&127]=value;gif-=1
     else:
      if value>>58&3==2:image_left=value&32767;image_done=0
      else:assert reg==14;gif=value&32767
    cursor+=16+count*16
   else:
    assert h>>28==3 and image_left==count
    src=word(cursor+4);assert 0x1b8e10<=src and src+count*16<=0x1b8e10+len(icons)
    buf,pos,size=registers[0x50],registers[0x51],registers[0x52];width=size&4095;height=size>>32&4095;assert width*height*4==count*16
    base=buf>>32&16383;pitch=buf>>48&63;dx=pos>>32&2047;dy=pos>>48&2047
    for k in range(count*4):
     x=dx+k%width;y=dy+k//width;offset=(base*256+((y//32)*pitch+x//64)*8192+blocks[y%32//8][x%64//8]*256+columns[y%8][x%8]*4)%4194304
     vram[offset:offset+4]=icons[src-0x1b8e10+k*4:src-0x1b8e10+k*4+4];pword=offset//4;bits[pword//8]|=1<<(pword%8)
    uploads.append(dict(source=hex(src),width=width,height=height,base=base,pitch=pitch));image_left=0;cursor+=16
  else:raise AssertionError('Unterminated source packet')
 assert len(uploads)==2 and len(queue[:qi])//16==25
 assert b[at:at+4194304]==vram;at+=4194304;assert b[at:]==bits
 assert row['error']is None and row['stops']==[]and row['queued_calls']==25 and row['final_queue_count']==0 and row['return_address']=='0xfffffffc'and row['final_world_sha256']==sha(reference)
 for q in(source,reference,p):pins[str(q)]=sha(q)
 rows.append(dict(font=name,original_instructions=row['original_instructions'],compared_world_bytes=len(want),queue_calls=25,completed_first_frame=True,uploads=uploads,compared_vram_bytes=len(vram),resident_words=sum(x.bit_count()for x in bits),compared_residency_bytes=len(bits),model_pixel_bytes=len(pixels),model_pixel_sha256=hashlib.sha256(pixels).hexdigest()))
assert all(sha(p)==h for p,h in pins.items())
report=dict(status='passed',results=rows,original_instructions=sum(r['original_instructions']for r in rows),compared_world_bytes=sum(r['compared_world_bytes']for r in rows),source_pins=pins,scope=__doc__+' Both original14c778 calls return normally. Initial construction frame only: original opacity zero and empty Label body preserved. Font/backend/cache fixture bindings and GS context/texture residency are explicit inputs; no device input, later nonempty glyphs, full bootstrap, physical hardware or PS2 pixel parity claim.')
(HERE/'original_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print({k:v for k,v in report.items()if k!='source_pins'})
