#!/usr/bin/env python3
"""Raw-socket HTTP/1.1 server for http_edge_test; checks server-side observations."""
import select
import socket
import socketserver
import subprocess
import sys
import threading
import time

lock = threading.Lock()
state = {"closed_after": None, "active": 0, "max_active": 0, "slow_body_client_closed": None,
         "hold_requests": 0, "connections": 0}


class Handler(socketserver.BaseRequestHandler):
    def read_request(self, buf):
        while b"\r\n\r\n" not in buf:
            chunk = self.request.recv(4096)
            if not chunk:
                return None, buf
            buf += chunk
        head, _, rest = buf.partition(b"\r\n\r\n")
        return head.split(b"\r\n")[0].split()[1].decode(), rest

    def respond(self, body, close=False):
        head = f"HTTP/1.1 200 OK\r\nContent-Length: {len(body)}\r\n"
        head += "Connection: close\r\n\r\n" if close else "\r\n"
        self.request.sendall(head.encode() + body)

    def handle(self):
        with lock:
            state["active"] += 1
            state["connections"] += 1
            state["max_active"] = max(state["max_active"], state["active"])
        try:
            buf = b""
            while True:
                path, buf = self.read_request(buf)
                if path is None:
                    return
                port = str(self.client_address[1]).encode()
                if path == "/port":
                    self.respond(port)
                elif path == "/port-close":
                    self.respond(port, close=True)
                    return
                elif path == "/hold":
                    with lock:
                        state["hold_requests"] += 1
                    time.sleep(0.3)
                    try:
                        self.respond(b"held")
                    except OSError:
                        return
                elif path == "/slow-body":
                    self.request.sendall(
                        b"HTTP/1.1 200 OK\r\nContent-Length: 1000000\r\n\r\n" + b"x" * 100)
                    closed = False
                    t0 = time.monotonic(); end = t0 + 10
                    while time.monotonic() < end:
                        r, _, _ = select.select([self.request], [], [], 0.1)
                        if r and not self.request.recv(1, socket.MSG_PEEK):
                            closed = True
                            state["closed_after"] = round(time.monotonic() - t0, 2)
                            break
                    with lock:
                        state["slow_body_client_closed"] = closed
                    return
                elif path == "/truncated":
                    self.request.sendall(
                        b"HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\n0123456789")
                    return
                elif path == "/empty":
                    return
                else:
                    self.request.sendall(b"HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\n\r\n")
        except OSError:
            pass
        finally:
            with lock:
                state["active"] -= 1


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    with Server(("127.0.0.1", 0), Handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        # A port that was free a moment ago and now has no listener.
        probe = socket.socket()
        probe.bind(("127.0.0.1", 0))
        refused_port = probe.getsockname()[1]
        probe.close()
        base = f"http://127.0.0.1:{server.server_address[1]}"
        try:
            out = subprocess.run([sys.argv[1], base, f"http://127.0.0.1:{refused_port}/"],
                                 timeout=60, check=True, capture_output=True, text=True)
            sys.stdout.write(out.stdout)
        finally:
            server.shutdown()
        # Chromium's HttpResponseBodyDrainer keeps a cancelled, unfinished
        # connection open for up to ~5 s trying to drain it before closing.
        if state["slow_body_client_closed"] is not True:
            raise RuntimeError("client did not close the connection after cancelling mid-body")
        if not 3 <= state["closed_after"] <= 8:
            raise RuntimeError(f"unexpected close delay after cancel: {state['closed_after']}s")
        if state["max_active"] > 7:  # 6 per-host cap plus one lingering idle socket
            raise RuntimeError(f"too many simultaneous connections: {state['max_active']}")
        print(f"server saw: connection closed {state['closed_after']}s after a mid-body cancel "
              f"(body drainer), max simultaneous connections {state['max_active']}, "
              f"{state['connections']} total")


if __name__ == "__main__":
    main()
