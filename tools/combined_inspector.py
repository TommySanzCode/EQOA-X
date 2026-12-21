"""Build a self-contained reader for the verified shared scene."""
import json
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.map_systems import OUT, ROOT, check
from tools import render_inspector

PAGE = OUT/'combined.html'


def build():
    data = json.loads((OUT/'combined.json').read_bytes())
    check([t['tick'] for t in data['ticks']]==list(range(1,35)),'unexpected stream trace')
    check(sum(len(f['substeps']) for f in data['frames'])==45,'unexpected movement trace')
    for f in data['frames']:
        f['heights'] = [s['position'][1] for s in f.pop('substeps')]
    del data['grids']
    template = (ROOT/'tools/combined_inspector.html').read_text('utf8')
    payload = json.dumps(data,separators=(',',':'),allow_nan=False)
    check('</' not in payload and template.count('/*data*/null')==1,'unsafe projection')
    return template.replace('/*data*/null',payload).encode('utf8')


if __name__=='__main__':
    if '--serve' in sys.argv:
        render_inspector.PAGE = PAGE
        with render_inspector.HTTPServer(('127.0.0.1',48173),render_inspector.LocalPage) as http:
            http.serve_forever()
    else:
        PAGE.write_bytes(build())
        print(PAGE,PAGE.stat().st_size,'bytes')
