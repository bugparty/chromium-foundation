#!/usr/bin/env python3
"""Verify streaming by requiring client acknowledgement before server EOF."""
import http.server
import os
import pathlib
import subprocess
import ssl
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

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                data = self.rfile.read(length)
                if (data != b'{"message":"hello"}' or
                        self.headers.get("Content-Type") != "application/json" or
                        self.headers.get("Authorization") != "Bearer test-token" or
                        self.headers.get("X-Foundation-Test") != "present"):
                    self.send_error(400)
                    return
                body = b'{"received":true}'
                self.send_response(201)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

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
        cert = pathlib.Path(directory) / "cert.pem"
        key = pathlib.Path(directory) / "key.pem"
        subprocess.run(
            ["openssl", "req", "-new", "-x509", "-newkey", "ec",
             "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes",
             "-keyout", str(key), "-out", str(cert), "-days", "1",
             "-subj", "/CN=localhost", "-addext", "subjectAltName=IP:127.0.0.1"],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        empty_dir = pathlib.Path(directory) / "empty-certs"
        empty_dir.mkdir()
        empty_file = pathlib.Path(directory) / "empty.pem"
        empty_file.write_text("")
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(cert, key)
        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            server.socket = tls.wrap_socket(server.socket, server_side=True)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                subprocess.run(
                    [sys.argv[1], f"https://127.0.0.1:{server.server_port}/",
                     str(marker), "reject-bad-cert"], timeout=20, check=True,
                    env={**os.environ, "SSL_CERT_FILE": str(empty_file),
                         "SSL_CERT_DIR": str(empty_dir)})
                marker.unlink()
                subprocess.run(
                    [sys.argv[1], f"https://127.0.0.1:{server.server_port}/",
                     str(marker)], timeout=20, check=True,
                    env={**os.environ, "SSL_CERT_FILE": str(cert),
                         "SSL_CERT_DIR": str(empty_dir)})
                if not marker.exists():
                    raise SystemExit("HTTPS response was not delivered incrementally")
                subprocess.run(
                    [sys.argv[1], f"https://127.0.0.1:{server.server_port}/",
                     str(marker), "post"], timeout=20, check=True,
                    env={**os.environ, "SSL_CERT_FILE": str(cert),
                         "SSL_CERT_DIR": str(empty_dir)})
            finally:
                server.shutdown()
                thread.join()
    print("Self-signed HTTPS certificate was rejected without trust and accepted with explicit trust")
    print("HTTPS JSON POST and headers verified")
    print("HTTP chunked SSE body arrived before server completed the response")


if __name__ == "__main__":
    main()
