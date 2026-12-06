#!/usr/bin/env python3
"""Verify streaming by requiring client acknowledgement before server EOF."""
import http.server
import os
import pathlib
import queue
import socket
import subprocess
import ssl
import sys
import tempfile
import threading
import time


def http2_server(listener, cert, key, failures, cancel=False):
    """A small HTTP/2 peer: accept one request and return a static response."""
    def receive_exact(conn, n):
        data = b""
        while len(data) < n:
            block = conn.recv(n - len(data))
            if not block:
                raise RuntimeError("HTTP/2 connection closed early")
            data += block
        return data

    def frame(kind, flags, stream, payload):
        return (len(payload).to_bytes(3, "big") + bytes((kind, flags)) +
                stream.to_bytes(4, "big") + payload)

    try:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert, key)
        context.set_alpn_protocols(["h2"])
        listener.settimeout(15)
        raw, _ = listener.accept()
        with raw, context.wrap_socket(raw, server_side=True) as conn:
            conn.settimeout(15)
            if conn.selected_alpn_protocol() != "h2":
                raise RuntimeError("HTTP/2 was not negotiated")
            if receive_exact(conn, 24) != b"PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n":
                raise RuntimeError("invalid HTTP/2 preface")
            conn.sendall(frame(4, 0, 0, b""))  # SETTINGS
            response_started = False
            while True:
                header = receive_exact(conn, 9)
                length = int.from_bytes(header[:3], "big")
                kind, flags = header[3], header[4]
                stream = int.from_bytes(header[5:], "big") & 0x7fffffff
                receive_exact(conn, length)
                if kind == 4 and not flags & 1:
                    conn.sendall(frame(4, 1, 0, b""))
                if cancel and response_started and kind == 0 and stream:
                    raise RuntimeError("unexpected DATA before reset")
                if cancel and response_started and kind == 3 and stream:
                    return
                if kind == 1 and stream:
                    if not flags & 4:
                        raise RuntimeError("unexpected fragmented request headers")
                    # HPACK: indexed :status 200, literal content-type using
                    # static-table name 31, and uncompressed value.
                    headers = b"\x88\x0f\x10\x10application/json"
                    if cancel:
                        conn.sendall(frame(1, 4, stream, headers))
                        response_started = True
                    else:
                        conn.sendall(frame(1, 4, stream, headers) +
                                     frame(0, 1, stream, b'{"received":true}'))
                        return
    except Exception as exc:
        failures.put(exc)


def main():
    with tempfile.TemporaryDirectory() as directory:
        marker = pathlib.Path(directory) / "first-read"

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_GET(self):
                if self.path == "http://foundation.invalid/proxy-test":
                    body = b'{"received":true}'
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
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

            def do_CONNECT(self):
                print("Proxy received CONNECT", flush=True)
                self.send_error(501)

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
        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler) as proxy:
            thread = threading.Thread(target=proxy.serve_forever, daemon=True)
            thread.start()
            try:
                subprocess.run(
                    [sys.argv[1], "http://foundation.invalid/proxy-test", str(marker),
                     "proxy", f"127.0.0.1:{proxy.server_port}"], timeout=20, check=True)
            finally:
                proxy.shutdown()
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
        trusted_dir = pathlib.Path(directory) / "trusted-certs"
        trusted_dir.mkdir()
        (trusted_dir / "test-ca.pem").write_bytes(cert.read_bytes())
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
                marker.unlink()
                subprocess.run(
                    [sys.argv[1], f"https://127.0.0.1:{server.server_port}/",
                     str(marker)], timeout=20, check=True,
                    env={**os.environ, "SSL_CERT_FILE": str(empty_file),
                         "SSL_CERT_DIR": str(trusted_dir)})
                if not marker.exists():
                    raise SystemExit("HTTPS response with SSL_CERT_DIR trust was not delivered")
                marker.unlink()
                subprocess.run(
                    [sys.argv[1], f"https://127.0.0.1:{server.server_port}/",
                     str(marker), "post"], timeout=20, check=True,
                    env={**os.environ, "SSL_CERT_FILE": str(cert),
                         "SSL_CERT_DIR": str(empty_dir)})
            finally:
                server.shutdown()
                thread.join()
        for cancel in (False, True):
          with socket.socket() as listener:
              listener.bind(("127.0.0.1", 0))
              listener.listen(1)
              failures = queue.Queue()
              thread = threading.Thread(target=http2_server,
                                        args=(listener, cert, key, failures, cancel), daemon=True)
              thread.start()
              try:
                  subprocess.run(
                      [sys.argv[1], f"https://127.0.0.1:{listener.getsockname()[1]}/",
                       str(marker), "h2-cancel" if cancel else "h2"], timeout=20, check=True,
                      env={**os.environ, "SSL_CERT_FILE": str(cert),
                           "SSL_CERT_DIR": str(empty_dir)})
              finally:
                  thread.join(timeout=20)
              if thread.is_alive():
                  raise RuntimeError("HTTP/2 server did not finish")
              if not failures.empty():
                  raise failures.get()
    print("Plain HTTP proxy received an absolute-form GET")
    print("HTTP/2 negotiated via ALPN and returned a response")
    print("Self-signed HTTPS certificate was rejected without trust and accepted with explicit trust")
    print("SSL_CERT_DIR certificate trust was honored")
    print("HTTPS JSON POST and headers verified")
    print("HTTP chunked SSE body arrived before server completed the response")


if __name__ == "__main__":
    main()
