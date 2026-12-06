#!/usr/bin/env python3
"""Verify streaming by requiring client acknowledgement before server EOF."""
import http.server
import pathlib
import subprocess
import sys
import tempfile
import threading
import time


def main():
    with tempfile.TemporaryDirectory() as directory:
        marker = pathlib.Path(directory) / "first-read"

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()

                def chunk(data):
                    self.wfile.write(f"{len(data):x}\r\n".encode() + data + b"\r\n")
                    self.wfile.flush()

                chunk(b"data: ")
                deadline = time.monotonic() + 10
                while not marker.exists() and time.monotonic() < deadline:
                    time.sleep(0.01)
                if not marker.exists():
                    return
                for data in (b"\xe9", b"\x9b", b"\xaa\n", b"\ndata: done\n\n"):
                    chunk(data)
                self.wfile.write(b"0\r\n\r\n")
                self.wfile.flush()

            def log_message(self, *_):
                pass

        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                result = subprocess.run(
                    [sys.argv[1], f"http://127.0.0.1:{server.server_port}/", str(marker)],
                    timeout=20, check=False)
                if result.returncode or not marker.exists():
                    raise SystemExit(result.returncode or 1)
            finally:
                server.shutdown()
                thread.join()
    print("HTTP chunked SSE body arrived before server completed the response")


if __name__ == "__main__":
    main()
