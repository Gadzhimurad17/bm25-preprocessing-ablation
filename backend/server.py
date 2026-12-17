import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit
from .repository import ROOT
from .service import SearchService


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == '/':
            body = (ROOT / 'frontend/index.html').read_bytes()
            mime = 'text/html'
        else:
            if url.path == '/api/report':
                data = service.report
            elif url.path == '/api/search':
                args = parse_qs(url.query)
                try:
                    data = service.search(args['q'][0], int(args['mask'][0]))
                except (ValueError, KeyError):
                    return self.send_error(400)
            else:
                return self.send_error(404)
            body = json.dumps(data).encode()
            mime = 'application/json'
        self.send_response(200)
        self.send_header('Content-Type', mime + '; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == '__main__':
    service = SearchService()
    ThreadingHTTPServer(('127.0.0.1', 8000), Handler).serve_forever()
