"""Produce an offline, self-contained view of the scene audit fixtures."""
from dataclasses import asdict
import json
from pathlib import Path
import sys
if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.portal import lava_rooms
from tools.map_systems import OUT, ROOT, check
from tools import render_inspector

PAGE=OUT/'scene.html'


def build():
    data=json.loads((OUT/'scene_views.json').read_bytes())
    rooms=lava_rooms()
    data['rooms']={k:asdict(rooms[k]) for k in (206,491,845)}
    check(len(data['frames'])==13 and len(data['rooms'][491]['portals'])==4,'inspector source')
    template=(ROOT/'tools/scene_inspector.html').read_text('utf8')
    return template.replace('/*fixture*/null',json.dumps(data,separators=(',',':'))).encode('utf8')


if __name__=='__main__':
    if '--serve' in sys.argv:
        render_inspector.PAGE=PAGE
        with render_inspector.HTTPServer(('127.0.0.1',48170),render_inspector.LocalPage) as server:
            server.serve_forever()
    else:
        data=build()
        PAGE.write_bytes(data)
        print(PAGE,len(data),'bytes')
