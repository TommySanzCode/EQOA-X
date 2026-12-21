"""Self-contained collision diagnostic for the verified room 206 fixtures."""
import json
from pathlib import Path
import sys
if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.collision_geometry import room206
from tools.map_systems import OUT, ROOT, check
from tools import render_inspector

PAGE = OUT/'contact.html'


def build():
    doc = json.loads((OUT/'contact.json').read_bytes())
    walk = doc['walk']
    check(walk['scale']==1 and len(walk['frames'])==8,'expected unit scale walk')
    points = []
    for frame in walk['frames']:
        for i,item in enumerate(frame['substeps']):
            ms = frame['ms']-200+min((i+1)*32,200)
            points.append([ms,item['position'],item['velocity'][2],item['flags']])
    probes = {(tuple(q['start']),tuple(q['end']),q['radius']):q for q in walk['probes']}
    moves = []
    for move in walk['moves']:
        contacts = [probes[tuple(a),tuple(b),r] for a,b,r in move['requests']]
        moves.append(dict(target=move['target'],result=move['result']['position'],contacts=contacts))
    data = dict(mesh=room206().triangles,path=points,start=walk['moves'][0]['start'],moves=moves)
    template = (ROOT/'tools/contact_inspector.html').read_text('utf8')
    return template.replace('/*data*/null',json.dumps(data,separators=(',',':'))).encode('utf8')


if __name__=='__main__':
    if '--serve' in sys.argv:
        render_inspector.PAGE = PAGE
        with render_inspector.HTTPServer(('127.0.0.1',48171),render_inspector.LocalPage) as http:
            http.serve_forever()
    else:
        PAGE.write_bytes(build())
        print(PAGE,PAGE.stat().st_size,'bytes')
