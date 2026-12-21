"""Build a self-contained offline chart from the two verified controller traces."""
import json
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.map_systems import OUT, ROOT, check
from tools import render_inspector

PAGE = OUT/'physics.html'


def build():
    stream = json.loads((OUT/'stream_physics.json').read_bytes())
    boundary = json.loads((OUT/'scene_physics.json').read_bytes())
    check(stream['linked']==boundary['linked'] and stream['archive']==boundary['archive'],
          'trace inputs differ')
    check([f['tick'] for f in stream['frames']]==list(range(1,18)) and stream['ms']==24,
          'unknown timeline')
    sites = [dict(room=s['room'],y=s['boundary'],samples=s['samples']) for s in boundary['sites']]
    data = dict(frames=stream['frames'],rooms=stream['rooms'],sites=sites)
    template = (ROOT/'tools/physics_inspector.html').read_text('utf8')
    payload = json.dumps(data,separators=(',',':'),allow_nan=False)
    check('</' not in payload and template.count('/*data*/null')==1,'unsafe projection')
    return template.replace('/*data*/null',payload).encode('utf8')


if __name__=='__main__':
    if '--serve' in sys.argv:
        render_inspector.PAGE = PAGE
        with render_inspector.HTTPServer(('127.0.0.1',48172),render_inspector.LocalPage) as http:
            http.serve_forever()
    else:
        PAGE.write_bytes(build())
        print(PAGE,PAGE.stat().st_size,'bytes')
