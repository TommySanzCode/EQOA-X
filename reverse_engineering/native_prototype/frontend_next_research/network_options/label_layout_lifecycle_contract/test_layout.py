"""Full owned-label image and cache comparison to original instruction chains."""
from pathlib import Path
import ctypes as C,hashlib,json,os,random,struct,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;NATIVE=HERE.parent/'label_layout_lifecycle_native';BASE=HERE.parent
from oracle import Oracle,OBJ,text
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
FIELDS={'x':0x5a0,'y':0x5a4,'width':0x5ac,'height':0x5b0,'bias':0x5d4,'border':0x8d4,'left':0x98c,'right':0x990,'top':0x994,'bottom':0x998,'pad_x':0x99c,'pad_y':0x9a0,'horizontal':0x9a4,'vertical':0x9a8,'spacing':0x9ac,'mode':0x9b4,'scale':0x9b8,'truncate':0x9d0,'ellipsis_width':0x930,'dirty':0x98}
def image(p,present=True):
 b=bytearray((i*29+0xa5)&255 for i in range(2528))
 defaults=dict(width=320*16,height=28*16,scale=0x3f2e147a,mode=1,truncate=1,ellipsis_width=192,dirty=2)
 for key,off in FIELDS.items():struct.pack_into('<I',b,off,p.get(key,defaults.get(key,0))&0xffffffff)
 struct.pack_into('<I',b,0x924,text.TEXT if present else 0)
 return bytes(b)
def compile():
 host=NATIVE/'host';host.mkdir(exist_ok=True);cc=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(cc.parent)+os.pathsep+env['PATH']
 sources=[NATIVE/'layout.cpp',NATIVE/'bridge.cpp',BASE/'label_lifecycle_native/font_measure.cpp',BASE/'text_draw_native/draw.cpp',BASE/'text_layout_native/text.cpp',BASE/'font_native/font.cpp']
 p=subprocess.run([str(cc),'-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror','-shared','-static-libgcc','-static-libstdc++',*map(str,sources),'-o',str(host/'layout.dll')],env=env,text=True,capture_output=True,timeout=60);(host/'compile.log').write_text(p.stdout+p.stderr);p.check_returncode()
 with os.add_dll_directory(str(cc.parent)):d=C.CDLL(str(host/'layout.dll'))
 d.label_layout_run.argtypes=[C.c_uint32,C.c_void_p,C.c_void_p,C.c_size_t,C.c_void_p,C.c_size_t,C.c_void_p,C.c_void_p,C.c_void_p,C.c_uint32];return d,sources
def main():
 d,sources=compile();rng=random.Random(0x154684);cases=instructions=compared=0;rows=[]
 for filename in('JAPANESE.PF','EUROPEAN.PF'):
  raw=(BASE/'font_recovery/assets'/filename).read_bytes();fb=C.create_string_buffer(raw);m=Oracle(raw)
  fixtures=[]
  for entry in(0x154988,0x154684,0x15439c):
   for dirty in(0,1,2,0xffffffff):
    for present in(False,True):fixtures.append((entry,image(dict(dirty=dirty),present),b'Network Settings\0',[0,0x3f800000,0,0,19,0xffffffef],False))
  for i in range(100):
   p=dict(x=rng.randrange(-512,513),y=rng.randrange(-256,257),width=rng.choice((-100,0,20,400,1200,5000)),height=448,bias=rng.randrange(-16,17),border=rng.randrange(17),left=16,right=32,top=48,bottom=64,pad_x=rng.randrange(100),pad_y=16,horizontal=rng.choice((-1,0,1,2,3)),vertical=rng.choice((-1,0,1,3,4,5)),spacing=rng.choice((-33,-17,-1,0,15,33)),mode=rng.choice((0,1,2,0xffffffff)),scale=rng.choice((0x3f2e147a,0x3f1930bd,0x3f1eb851)),truncate=rng.randrange(2),ellipsis_width=rng.choice((0,1,192,9999,0x7fffffff,0x80000000,0xffffffff)),dirty=rng.choice((0,1,2)))
   body=rng.choice((b'Network Settings\0',b'Add Setting\0',b'Long Setting Name For Width Check\0',b'\0',b'AB\0'))
   cached_scale=rng.choice((0,p['scale'],0x3f800000));cached_spacing=rng.choice((0,p['spacing']))
   cache=[cached_scale,rng.choice((0x3f800000,p['scale'])),cached_spacing&0xffffffff,rng.choice((-3,0,2))&0xffffffff,19,0xffffffef]
   fixtures.append((rng.choice((0x154988,0x154684,0x15439c)),image(p),body,cache,bool(i&1)))
  # Deliberately stale ellipsis cache: original layout never measures it.
  for width in(0,1,192,9999,0x7fffffff,0x80000000,0xffffffff):fixtures.append((0x154988,image(dict(width=240,ellipsis_width=width)),b'ABCDE\0',[0,0x3f800000,0,0,19,0xffffffef],False))
  for scale,spacing in((0,-17),(0x3f1930bd,-33),(0x3f800000,33),(0x40800000,65536)):
   fixtures.append((0x154988,image(dict(width=240,scale=scale,spacing=spacing)),b'ABCDE\0',[0xbf800000,0x3f800000,0x7fffffff,0,19,0xffffffef],False))
  for value in(-1048576,1048576):fixtures.append((0x154988,image(dict(x=value,y=value,width=value,height=value,bias=value,border=value,left=value,right=value,top=value,bottom=value,pad_x=value,pad_y=value,truncate=0)),b'Bounds\0',[0,0x3f800000,0,0,19,0xffffffef],False))
  for body in(b'A\xc3\xa9B\0','日本語'.encode()+b'\0'):
   # The collection-specific missing truncation-glyph path is separately a
   # typed boundary; unclipped layout still exercises original fallback.
   fixtures.append((0x154988,image(dict(truncate=0)),body,[0,0x3f800000,0,0,19,0xffffffef],False))
  for entry,obj,body,cache,mutate in fixtures:
   expected,ecache,eresult,events,n=m.label_call(entry,obj,body,cache,mutate)
   ob=C.create_string_buffer(obj);tb=C.create_string_buffer(body);nc=(C.c_uint32*6)(*cache);result=(C.c_uint32*2)(0xa5a5a5a5,0x5a5a5a5a);ne=(C.c_uint32*17)()
   status=d.label_layout_run(entry,ob,fb,len(raw),tb,len(body),nc,result,ne,mutate)
   assert status==0,(filename,entry,body,status)
   actual=bytes(ob)[:2528]
   assert actual==expected,(filename,hex(entry),body,[(hex(i),actual[i:i+4].hex(),expected[i:i+4].hex())for i in range(0,2528,4)if actual[i:i+4]!=expected[i:i+4]])
   assert list(nc)==ecache,(list(nc),ecache)
   assert list(result)==eresult,(list(result),eresult)
   assert ne[16]==len(events) and list(ne)[:4*ne[16]]==sum(events,[]),(list(ne),events)
   cases+=1;instructions+=n;compared+=2528+24+8+16*len(events)
   if cases<=3:rows.append(dict(entry=hex(entry),body=body.hex(),events=events))
  cache=[0,0x3f800000,0,0,19,0xffffffef];m.setup()
  for i in range(16):
   entry=0x154684;body=b'Live cached label\0';p=dict(width=240+16*i,spacing=(-33,-33,15,15)[i%4],scale=(0x3f2e147a,0x3f2e147a,0x3f1930bd,0x3f1930bd)[i%4],ellipsis_width=32*i)
   obj=image(p);expected,ecache,eresult,events,n=m.label_call(entry,obj,body,cache,False,reset=False)
   ob=C.create_string_buffer(obj);tb=C.create_string_buffer(body);nc=(C.c_uint32*6)(*cache);result=(C.c_uint32*2)();ne=(C.c_uint32*17)()
   status=d.label_layout_run(entry,ob,fb,len(raw),tb,len(body),nc,result,ne,False)
   assert status==0 and bytes(ob)[:2528]==expected and list(nc)==ecache and list(result)==eresult
   assert ne[16]==len(events)and list(ne)[:4*ne[16]]==sum(events,[])
   cache=list(nc);cases+=1;instructions+=n;compared+=2528+24+8+16*len(events)
  print(json.dumps(dict(font=filename,cases=cases,instructions=instructions)),flush=True)
 files=sources+[NATIVE/'layout.hpp',HERE/'test_layout.py',HERE/'oracle.py',HERE/'source.py',HERE/'source_evidence.json',HERE/'source_words.json']
 report=dict(status='passed',cases=cases,compared_bytes=compared,original_instructions=instructions,source_pins={str(p):sha(p)for p in files},font_pins={str(BASE/'font_recovery/assets'/n):sha(BASE/'font_recovery/assets'/n)for n in('JAPANESE.PF','EUROPEAN.PF')},sample_rows=rows,emulator_executed=False,scope='Original154988 and outer154684/15439c words with complete PFont measurement/lookup. Real inherited1565f4 and inherited14e218 resize are controlled services. Finite ordinary-text binary32 model; source cache and all2528 object bytes compared.')
 (HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status='passed',cases=cases,compared_bytes=compared,original_instructions=instructions)))
if __name__=='__main__':main()
