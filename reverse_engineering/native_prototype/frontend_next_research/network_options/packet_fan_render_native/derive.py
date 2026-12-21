"""Immutable packet-render successor adding original untextured triangle fans."""
from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent;PRIOR=HERE.parent/'packet_render_native';verify='--verify'in sys.argv;pins={}
for name in('render.hpp','render.cpp','bridge.cpp','boundaries.cpp','test_render.py','test_boundaries.py'):
 p=PRIOR/name;pins[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest();t=p.read_text().replace('ntgui_packet_render','ntgui_packet_fan_render')
 if name=='render.cpp':
  t=t.replace('s.previous[0]=s.previous[1];s.previous[1]=v;', 'if((s.primitive&7u)==4)s.previous[0]=s.previous[1];s.previous[1]=v;')
  t=t.replace('value!=0x54c)', 'value!=0x54c&&value!=0x145&&value!=0x14d&&value!=0x545&&value!=0x54d)')
 if name=='render.hpp':t=t.replace('is original Core untextured strips and Composite XYOFFSET/SCISSOR packets.', 'includes original Core strips, Pane fans/strips and Composite context packets.')
 out=HERE/name
 if verify:assert out.read_text()==t,out
 else:
  if out.exists():raise FileExistsError(out)
  out.write_text(t,encoding='utf-8',newline='\n')
report=dict(source_pins=pins,scope=__doc__);p=HERE/'derivation.json'
if verify:assert json.loads(p.read_text())==report
else:p.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
print('fan renderer derivation verified'if verify else 'fan renderer derived')
