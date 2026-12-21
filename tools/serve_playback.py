"""Serve only the generated offline document on loopback for browser tests."""
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import sys

PAGE = Path(__file__).resolve().parents[1]/'analysis/playback.html'


class Replay(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ('/','/playback.html','/favicon.ico'):
            self.send_error(404)
            return
        if self.path == '/favicon.ico':
            self.send_response(204)
            self.end_headers()
            return
        data = PAGE.read_bytes()
        self.send_response(200)
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv)>1 else 48168
    with HTTPServer(('127.0.0.1',port), Replay) as server:
        print(f'http://127.0.0.1:{port}/',flush=True)
        server.serve_forever()
