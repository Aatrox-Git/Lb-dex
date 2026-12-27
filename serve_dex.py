#!/usr/bin/env python3
"""Minimal local SPA HTTP server for the custom FireRed Hack Pokedex."""

import http.server
import os
import socketserver
import sys
import urllib.parse

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))


class SpaHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT_DIR, **kwargs)

    def send_head(self):
        parsed = urllib.parse.urlparse(self.path)
        rel_path = urllib.parse.unquote(parsed.path).lstrip("/")
        target = os.path.join(ROOT_DIR, rel_path)
        # If the path maps to an existing file (or directory with index.html), serve normally.
        if rel_path == "" or os.path.isfile(target) or (os.path.isdir(target) and os.path.isfile(os.path.join(target, "index.html"))):
            return super().send_head()
        # Fallback SPA route (e.g. /pokemon/kubfu, /moves/, /encounters/) -> serve index.html
        if "." not in os.path.basename(rel_path):
            self.path = "/index.html"
            return super().send_head()
        return super().send_head()

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("127.0.0.1", port), SpaHandler) as httpd:
        print(f"Serving FireRed Hack Pokedex at http://127.0.0.1:{port}/")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nStopped.")


if __name__ == "__main__":
    main()
