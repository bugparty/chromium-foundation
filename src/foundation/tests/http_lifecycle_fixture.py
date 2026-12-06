#!/usr/bin/env python3
import http.server
import subprocess
import sys
import threading
import time


def main():
    barrier = threading.Barrier(3, timeout=5)
    arrivals = []
    stalled = []
    lock = threading.Lock()

    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self):
            if self.path == "/reuse":
                payload = str(self.client_address[1]).encode()
            elif self.path == "/concurrent":
                with lock:
                    arrivals.append(time.monotonic())
                try:
                    barrier.wait()
                except threading.BrokenBarrierError:
                    self.send_error(500)
                    return
                payload = b"concurrent"
            elif self.path in ("/cancel", "/timeout"):
                with lock:
                    stalled.append(self.path)
                time.sleep(1)
                return
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *_):
            pass

    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            subprocess.run([sys.argv[1], f"http://127.0.0.1:{server.server_port}"],
                           timeout=20, check=True)
            if len(arrivals) != 3:
                raise RuntimeError("concurrent requests did not overlap")
            if sorted(stalled) != ["/cancel", "/timeout"]:
                raise RuntimeError(f"stalled requests not received: {stalled}")
        finally:
            server.shutdown()
            thread.join()
    print("HTTP connection reuse, three concurrent requests, cancellation and deadline passed")


if __name__ == "__main__":
    main()
