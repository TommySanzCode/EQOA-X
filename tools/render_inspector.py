"""Assemble an offline page from saved packets and rendered pixels."""
import base64
from http.server import BaseHTTPRequestHandler,HTTPServer
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'analysis/render'
PAGE=OUT/'index.html'


def encode(blob):
    return base64.b64encode(blob).decode('ascii')


def build():
    import csv
    from hashlib import sha256
    def image(name,digest):
        data=(OUT/name).read_bytes()
        if sha256(data).hexdigest()!=digest: raise ValueError(name)
        return 'data:image/png;base64,'+encode(data)
    frames=[]
    room=json.loads((OUT/'room.json').read_bytes())
    for view in room['views']:
        file='room_'+view['view']
        blob=(OUT/(file+'.bin')).read_bytes()
        if sha256(blob).hexdigest()!=view['stream_sha256']: raise ValueError(file)
        frames.append(dict(name='Room 206 · '+view['view'],source='LAVASTM.ESF',size=768,
                           png=image(file+'.png',view['image_sha256']),stream=file+'.bin',base=0,
                           payload=encode(blob),triangles=view['triangles'],q=0x225))
    report=json.loads((OUT/'report.json').read_bytes())
    blob=(OUT/'path1.bin').read_bytes()
    if sha256(blob).hexdigest()!=report['sha256']: raise ValueError('path1')
    with (OUT/'packets.tsv').open() as f:
        rows=list(csv.DictReader(f,delimiter='\t'))
    for ref in report['frames']:
        selected=[r for r in rows if int(r['ms'])==ref['ms']]
        start=int(selected[0]['offset'])
        end=int(selected[-1]['offset'])+int(selected[-1]['bytes'])
        frames.append(dict(name='Armor · '+str(ref['ms'])+' ms',source='CHAR.ESF',size=512,
                           png=image(ref['file'],ref['sha256']),stream='path1.bin',base=start,
                           payload=encode(blob[start:end]),triangles=ref['triangles'],q=0x29c))
    template=(ROOT/'tools/render_inspector.html').read_text(encoding='utf8')
    PAGE.write_text(template.replace('/*frames*/[]',json.dumps(frames,separators=(',',':'))),encoding='utf8')
    print(PAGE,len(frames),'views')


class LocalPage(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path=='/favicon.ico':
            self.send_response(204)
            self.end_headers()
            return
        if self.path!='/':
            self.send_error(404)
            return
        data=PAGE.read_bytes()
        self.send_response(200)
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__=='__main__':
    if '--serve' in sys.argv:
        with HTTPServer(('127.0.0.1',48169),LocalPage) as http:
            http.serve_forever()
    else: build()
