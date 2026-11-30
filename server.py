#!/usr/bin/env python3
"""Local-only Focus Day web server and Ollama proxy. Uses Python standard library."""
import sys
import os
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parent
OLLAMA = 'http://127.0.0.1:11434'

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_GET(self):
        if self.path == '/ollama/api/tags':
            self.proxy_ollama('GET', '/api/tags')
        elif self.path.startswith('/ollama/'):
            self.send_error(404, 'Only the Ollama tags and chat endpoints are enabled.')
        else:
            super().do_GET()

    def do_POST(self):
        if self.path == '/ollama/api/chat':
            self.proxy_ollama('POST', '/api/chat')
        else:
            self.send_error(404, 'Only the local Ollama chat endpoint is enabled.')

    def proxy_ollama(self, method, target):
        length = int(self.headers.get('Content-Length', '0'))
        body = self.rfile.read(length) if length else None
        req = Request(OLLAMA + target, data=body, method=method,
                      headers={'Content-Type': self.headers.get('Content-Type', 'application/json')})
        try:
            with urlopen(req, timeout=300) as response:
                payload = response.read()
                self.send_response(response.status)
                self.send_header('Content-Type', response.headers.get('Content-Type', 'application/json'))
                self.send_header('Content-Length', str(len(payload)))
                self.send_header('Cache-Control', 'no-store')
                self.end_headers()
                self.wfile.write(payload)
        except HTTPError as e:
            payload = e.read()
            self.send_response(e.code)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        except (URLError, TimeoutError) as e:
            payload = json.dumps({'error': 'Cannot reach Ollama at 127.0.0.1:11434. Make sure Ollama is running.', 'detail': str(e)}).encode()
            self.send_response(502)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    def log_message(self, fmt, *args):
        print('%s - %s' % (self.address_string(), fmt % args))

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 8000))
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        port = int(sys.argv[1])
    server = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    print(f'Focus Day running at http://127.0.0.1:{port}')
    print(f'Local-only server; press Ctrl+C to stop. Ollama must be running on port 11434.')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\nStopping Focus Day server...')
        server.server_close()
