"""Compiled ordinary stream compared to complete original source execution."""
from pathlib import Path
import importlib.util,sys,struct,hashlib,json,os,subprocess,random
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'glyph_stream_contract'))
from original import Machine,base,bits
from test_stream import normalize,LABELS
from cache_model import Font
OUT=HERE/'host';FONT_DIR=HERE.parent/'font_recovery/assets'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def context_words(s):return s['glyph']+s['projection']+s['position']+s['color']+[s['extra_advance'],s['advance_override']]
def expected(m,x):
 s=x['state'];values=[x['result'],0,len(bytes.fromhex(x['packet_hex']))//16,s['cursor']-base.TEXT]
 for row in normalize(s):values.extend([row['record'],row['code'],row['uploaded'],row['slot']&0xffffffff,row['face'],row['bitmap'],row['metrics']])
 values+=s['layout']+[s['face']-base.FONT if s['face']else 0,s['material_pending']]+s['position']
 events=[];geometry=None;font=Font(m.font)
 for e in x['events']:
  if e['event']=='geometry':geometry=e['state'];continue
  if e['event']!='return' or e['kind']not in('format','upload','material','glyph'):continue
  if e['result']!=(0 if e['kind']=='glyph'else 1):continue
  kind={'format':1,'upload':2,'material':3,'glyph':4}[e['kind']];state=geometry if kind==4 else e['after'];r=normalize(state)[0];g=font.lookup(r['code']);packet=bytes.fromhex(e['packet_hex'])
  if kind==1:
   qwords=8;address=struct.unpack_from('<I',packet,116)[0];body=[64]+list(m.bytes(address,64))
  elif kind==2:
   cw,ch=state['layout'][1:3];size=cw*ch//2;n=(size+15)//16;qwords=n+9;offset=packet.find(struct.pack('<QQ',0x0800000000000000+n,0));assert offset>=0;body=[size]+list(packet[offset+16:offset+16+size])
  elif kind==3:qwords=4;body=[struct.unpack_from('<Q',packet,32)[0],struct.unpack_from('<Q',packet,48)[0]]
  else:
   qwords=40;packet=packet[-640:];body=[struct.unpack_from('<Q',packet,32)[0],0x302ec0000000800c,0x512]+e['after']['position']
   for i in range(12):
    w=list(struct.unpack_from('<12I',packet,64+i*48));body+=w[:3]+w[4:]
   geometry=None
  events+=[kind,r['code'],r['record'],r['slot']&0xffffffff,qwords,r['face']]+body
 return values+[len(events)]+events
def main():
 OUT.mkdir(exist_ok=True);compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
 files=[HERE/'stream.hpp',HERE/'stream.cpp',HERE/'bridge.cpp',HERE/'test_native.py',HERE.parent/'font_native/font.hpp',HERE.parent/'font_native/font.cpp',HERE.parent/'font_geometry/geometry.hpp']
 files+=list((HERE.parent/'glyph_stream_contract').glob('*.py'))+[HERE.parent/'glyph_stream_contract/source_words.json',HERE.parent/'glyph_stream_contract/source_evidence.json']
 pins={str(p):sha(p)for p in files}
 build=subprocess.run([str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-ffp-contract=off','-fno-fast-math',str(HERE/'stream.cpp'),str(HERE.parent/'font_native/font.cpp'),str(HERE/'bridge.cpp'),'-o',str(OUT/'bridge.exe')],env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
 (OUT/'compile.log').write_text(build.stdout);build.check_returncode()
 commands=[];answers=[];cases=[];instructions=0
 def machine(name,scale=0x3f2e147a,spacing=0,position=(0.,0.)):
  nonlocal instructions
  raw=(FONT_DIR/name).read_bytes();pins[str(FONT_DIR/name)]=sha(FONT_DIR/name);m=Machine(raw);instructions+=m.initialize();x=m.draw(b'\0',scale=scale,spacing=spacing,position=position);instructions+=x['instructions']
  commands.append('init '+name+' '+' '.join(map(str,context_words(x['state']))));return m
 def check(m,text,capacity=4096,resume=False,fill=0):
  nonlocal instructions
  x=m.stream(text,capacity,resume,fill);assert not m.calls;instructions+=x['instructions'];commands.append(f'draw {capacity} {int(resume)} {text.hex()}');answers.append(expected(m,x));cases.append(dict(text=text.hex(),capacity=capacity,resume=resume));return x
 for name in('JAPANESE.PF','EUROPEAN.PF'):
  for scale,space,pos in[(0x3f1930bd,0,(0.,0.)),(0x3f2e147a,-7,(-43.125,8.75)),(0x3f1eb851,3,(29.375,-4.125))]:
   m=machine(name,scale,space,pos)
   for text in LABELS+[b'ABBA',b'ABCDABACD',b'\xed\xa0\x98A\xe3\x81\x82B',b'\xf0\x9f\x98\x80AB',b'\xef\xbb\xbfA\xef\xbf\xbeB']:
    check(m,text+b'\0')
  for cap in[0,7,8,9,44,45,46,48,49,50,88,89,90,125,126,127,165,166,167,205,206,245,246]:
   m=machine(name);x=check(m,b'ABBA\0',cap)
   for cap2 in[0,8,44,45,48,49,89,128,4096]:
    if x['result']==0:break
    x=check(m,b'ABBA\0',cap2,True)
   assert x['result']==0
  for text in[b'\x80',b'A\x80',b'AB\xf0\x90\x80',b'AB\xe3\x81',b'\xc0\x80AB',b'AB\xc0\x80C',b'\xc1\x81',b'\xe0\x81\x81',b'\xf0\x80\x81\x81',b'A\xf7\xbf\xbf\xbfB']:
   m=machine(name);check(m,text+b'\0')
  rng=random.Random(0x18c7f8);m=machine(name)
  for _ in range(60):
   text=''.join(chr(rng.choice(list(range(32,127))+[0xd818,0x3042,0x65e5,0xa1]))for _ in range(rng.randrange(1,12))).encode('utf8','surrogatepass')+b'\0'
   x=check(m,text,rng.choice([45,89,128,256,512,4096]))
   if x['result']:check(m,text,4096,True)
 run=subprocess.run([str(OUT/'bridge.exe'),str(FONT_DIR)],input='\n'.join(commands)+'\n',env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60)
 (OUT/'native_output.txt').write_text(run.stdout);run.check_returncode();rows=run.stdout.splitlines();assert len(rows)==len(answers),(len(rows),len(answers));values=0
 for index,(line,answer)in enumerate(zip(rows,answers)):
  actual=list(map(int,line.split()));values+=len(answer)
  if actual!=answer:
   (OUT/'mismatch.json').write_text(json.dumps(dict(index=index,case=cases[index],expected=answer,actual=actual,differences=[(i,a,b)for i,(a,b)in enumerate(zip(answer,actual))if a!=b][:100]),indent=2));raise AssertionError(('Native stream/source difference',index,cases[index]))
 assert all(sha(p)==h for p,h in pins.items())
 report=dict(status='passed',stream_calls=len(answers),compared_values=values,original_instructions=instructions,external_services=0,inputs=pins,limits='Bounded three-record ordinary renderer, actual PF source uploads, material and consumed geometry fields; shader/raster/GS completion and17f728 wrapper/style control integration remain separate. No actual PS2/Xbox execution or complete visual parity.')
 (OUT/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='inputs'}))
if __name__=='__main__':main()
