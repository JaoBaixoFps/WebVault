import threading
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer


class OfflineServer:
    def __init__(self):
        self.httpd = None
        self.thread = None
        self.port = 0

    def start(self, directory: str) -> str:
        self.stop()
        handler = functools.partial(SimpleHTTPRequestHandler, directory=directory)
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        return f"http://127.0.0.1:{self.port}/"

    def stop(self):
        if self.httpd:
            self.httpd.shutdown()
            self.httpd.server_close()
            self.httpd = None
