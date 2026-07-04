import asyncio
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

from agent import run

# Single-threaded stdlib server; enough for a local single-user demo.


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/":
            self.send_error(404)
            return
        self._send(200, "text/html", open("index.html", "rb").read())

    def do_POST(self):
        if self.path != "/ask":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", 0))
        question = json.loads(self.rfile.read(length))["question"]
        answer = asyncio.run(run(question))
        self._send(200, "application/json", answer.model_dump_json().encode())

    def _send(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print("Open http://localhost:8000")
    HTTPServer(("", 8000), Handler).serve_forever()
