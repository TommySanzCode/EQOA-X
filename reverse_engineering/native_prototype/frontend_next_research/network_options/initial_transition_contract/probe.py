from pathlib import Path
import json
from original import Original,SCREEN,SIDEBAR,LABELS
HERE=Path(__file__).resolve().parent
geometry={SCREEN:(0,75*16,640*16,298*16),SIDEBAR:(0,85*16,180*16,26*16)}
geometry.update({label:(16*16,6*16,320*16,28*16) for label in LABELS})
h=Original(geometry);h.begin();trace=[dict(tick=0,**h.snapshot())]
for i in range(1,65):h.tick();trace.append(dict(tick=i,**h.snapshot()))
(HERE/'probe.json').write_text(json.dumps(dict(instructions=h.instructions,trace=trace),indent=2)+'\n')
print(json.dumps([dict(tick=r['tick'],active=sum(bool(w[0]) for w in r['records']),blocked=r['blocked'],deferred=r['deferred'],opacity=r['opacity']) for r in trace if r['tick'] in (0,1,2,3,20,30,31,32,33,34,55,56,57,58,59,60,64)],indent=2))
