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


def http2_server(listener, cert, key, failures, cancel=False, streams=1):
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
            responded = 0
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
                        responded += 1
                        if responded >= streams:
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
        root_key = pathlib.Path(directory) / "root.key"
        root_csr = pathlib.Path(directory) / "root.csr"
        root_cert = pathlib.Path(directory) / "root.pem"
        root_ext = pathlib.Path(directory) / "root.ext"
        root_ext.write_text(
            "basicConstraints=critical,CA:TRUE\n"
            "keyUsage=critical,keyCertSign,cRLSign\n"
            "subjectKeyIdentifier=hash\n")
        intermediate_key = pathlib.Path(directory) / "intermediate.key"
        intermediate_csr = pathlib.Path(directory) / "intermediate.csr"
        intermediate_cert = pathlib.Path(directory) / "intermediate.pem"
        intermediate_ext = pathlib.Path(directory) / "intermediate.ext"
        intermediate_ext.write_text(
            "basicConstraints=critical,CA:TRUE,pathlen:0\n"
            "keyUsage=critical,keyCertSign,cRLSign\n"
            "subjectKeyIdentifier=hash\n"
            "authorityKeyIdentifier=keyid,issuer\n")
        key = pathlib.Path(directory) / "server.key"
        server_csr = pathlib.Path(directory) / "server.csr"
        cert = pathlib.Path(directory) / "server-chain.pem"
        server_ext = pathlib.Path(directory) / "server.ext"
        server_ext.write_text(
            "basicConstraints=critical,CA:FALSE\n"
            "keyUsage=critical,digitalSignature,keyEncipherment\n"
            "extendedKeyUsage=serverAuth\n"
            "subjectAltName=IP:127.0.0.1\n"
            "subjectKeyIdentifier=hash\n"
            "authorityKeyIdentifier=keyid,issuer\n")

        def run_openssl(*args):
            subprocess.run(["openssl", *map(str, args)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        def new_key_and_csr(key_path, csr_path, common_name):
            run_openssl("req", "-new", "-newkey", "ec", "-pkeyopt",
                        "ec_paramgen_curve:prime256v1", "-nodes", "-keyout",
                        key_path, "-out", csr_path, "-subj", f"/CN={common_name}")

        new_key_and_csr(root_key, root_csr, "Foundation Test Root")
        run_openssl("x509", "-req", "-in", root_csr, "-signkey", root_key,
                    "-out", root_cert, "-days", "1", "-extfile", root_ext)
        new_key_and_csr(intermediate_key, intermediate_csr,
                        "Foundation Test Intermediate")
        run_openssl("x509", "-req", "-in", intermediate_csr, "-CA", root_cert,
                    "-CAkey", root_key, "-CAcreateserial", "-out", intermediate_cert,
                    "-days", "1", "-extfile", intermediate_ext)
        new_key_and_csr(key, server_csr, "localhost")
        leaf_cert = pathlib.Path(directory) / "server.pem"
        run_openssl("x509", "-req", "-in", server_csr, "-CA", intermediate_cert,
                    "-CAkey", intermediate_key, "-CAcreateserial", "-out", leaf_cert,
                    "-days", "1", "-extfile", server_ext)
        cert.write_bytes(leaf_cert.read_bytes() + intermediate_cert.read_bytes())
        run_openssl("verify", "-CAfile", root_cert, "-untrusted", intermediate_cert,
                    leaf_cert)
        empty_dir = pathlib.Path(directory) / "empty-certs"
        empty_dir.mkdir()
        empty_file = pathlib.Path(directory) / "empty.pem"
        empty_file.write_text("")
        trusted_dir = pathlib.Path(directory) / "trusted-certs"
        trusted_dir.mkdir()
        (trusted_dir / "test-ca.pem").write_bytes(root_cert.read_bytes())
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
                    env={**os.environ, "SSL_CERT_FILE": str(root_cert),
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
                    env={**os.environ, "SSL_CERT_FILE": str(root_cert),
                         "SSL_CERT_DIR": str(empty_dir)})
            finally:
                server.shutdown()
                thread.join()
        for mode in ("h2", "h2-cancel", "h2-multi"):
          cancel = mode == "h2-cancel"
          with socket.socket() as listener:
              listener.bind(("127.0.0.1", 0))
              listener.listen(1)
              failures = queue.Queue()
              # h2-multi: 8 concurrent requests must share the ONE connection this
              # server accepts; a second connection would never be accepted.
              thread = threading.Thread(target=http2_server,
                                        args=(listener, cert, key, failures, cancel,
                                              8 if mode == "h2-multi" else 1), daemon=True)
              thread.start()
              try:
                  subprocess.run(
                      [sys.argv[1], f"https://127.0.0.1:{listener.getsockname()[1]}/",
                       str(marker), mode], timeout=20, check=True,
                    env={**os.environ, "SSL_CERT_FILE": str(root_cert),
                           "SSL_CERT_DIR": str(empty_dir)})
              finally:
                  thread.join(timeout=20)
              if thread.is_alive():
                  raise RuntimeError("HTTP/2 server did not finish")
              if not failures.empty():
                  raise failures.get()
    print("Plain HTTP proxy received an absolute-form GET")
    print("HTTP/2 negotiated via ALPN and returned a response")
    print("Eight concurrent HTTP/2 streams shared one connection")
    print("Self-signed HTTPS certificate was rejected without trust and accepted with explicit trust")
    print("SSL_CERT_DIR certificate trust was honored")
    print("HTTPS JSON POST and headers verified")
    print("HTTP chunked SSE body arrived before server completed the response")


if __name__ == "__main__":
    main()
