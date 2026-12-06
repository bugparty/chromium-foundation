#!/usr/bin/env python3
"""Repeatable runtime measurements for Foundation executables.

Usage: tools/measure.py BUILD_DIR   (a GN out dir holding foundation_smoke_test and
perf_probe, e.g. work/foundation-extracted-sysroot/src/out/Measure)

Serves local HTTP over loopback from a Python threaded server, so numbers mix
client and server cost; they are for comparing Foundation builds on one host, not
absolute network performance. Prints a Markdown report with host metadata.
"""
import http.server, json, os, platform, re, shutil, socketserver, statistics, subprocess, sys, tempfile, threading, time
from pathlib import Path

build = Path(sys.argv[1]).resolve()
smoke, probe = build / "foundation_smoke_test", build / "perf_probe"
for p in (smoke, probe):
    if not p.is_file():
        sys.exit(f"missing {p}")
src = build.parent.parent
strip = src / "third_party/llvm-build/Release+Asserts/bin/llvm-strip"

class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True
    chunk = b"x" * (1 << 20)
    def do_GET(self):
        if self.path.startswith("/big"):
            mb = int(self.path.split("mb=")[1])
            self.send_response(200); self.send_header("Content-Length", str(mb << 20)); self.end_headers()
            for _ in range(mb):
                self.wfile.write(self.chunk)
        else:
            # One write for headers+body: separate small writes trigger a ~40 ms
            # Nagle/delayed-ACK stall that would measure the server, not Foundation.
            body = b"y" * 1024
            self.wfile.write(b"HTTP/1.1 200 OK\r\nContent-Length: 1024\r\n\r\n" + body)
    def log_message(self, *_): pass

class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    request_queue_size = 256

def kv(text):
    return {k: float(v) for k, v in (l.split("=") for l in text.split() if "=" in l)}

def run_probe(*a):
    return kv(subprocess.run([str(probe), *map(str, a)], capture_output=True, text=True, timeout=300, check=True).stdout)

def out(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout.strip().splitlines()[0]
    except Exception:
        return "unknown"

server = Server(("127.0.0.1", 0), Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{server.server_address[1]}"
lines = []
def say(s=""):
    print(s); lines.append(s)

cpu = out(["sh", "-c", "grep -m1 'model name' /proc/cpuinfo | cut -d: -f2"])
gov = out(["sh", "-c", "cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null"])
args = (build / "args.gn").read_text()
say(f"Host: {out(['sh','-c','. /etc/os-release; echo $PRETTY_NAME'])}, kernel {platform.release()}, {os.cpu_count()} logical CPUs ({cpu.strip()}), governor {gov}")
say(f"Compiler: {out([str(src/'third_party/llvm-build/Release+Asserts/bin/clang'), '--version'])}")
say(f"Build dir: {build} (is_debug/symbol_level/sysroot/BRP: " +
    ", ".join(re.findall(r"^(is_debug|symbol_level|use_sysroot|enable_backup_ref_ptr_support) = (\S+)", args, re.M).__repr__().replace("'", "").split("), (")) + ")")
say(f"Git HEAD of project: {out(['git','-C',str(Path(__file__).resolve().parent.parent),'rev-parse','--short','HEAD'])}; loopback HTTP via Python {platform.python_version()} server")
say()
say("| Measurement | Result |")
say("|---|---|")
for exe in (smoke, probe):
    size = exe.stat().st_size
    with tempfile.TemporaryDirectory() as d:
        stripped = Path(d) / exe.name
        subprocess.run([str(strip), "-o", str(stripped), str(exe)], check=True)
        say(f"| `{exe.name}` size | {size:,} B as built; {stripped.stat().st_size:,} B stripped (`llvm-strip`) |")
times = []
for _ in range(100):
    t = time.perf_counter(); subprocess.run([str(smoke)], check=True, capture_output=True); times.append((time.perf_counter() - t) * 1000)
times.sort()
say(f"| Startup to exit, `foundation_smoke_test` (100 runs, warm cache) | min {times[0]:.1f} ms, median {statistics.median(times):.1f} ms, p95 {times[94]:.1f} ms |")
idle = [run_probe("idle", 3) for _ in range(5)]
say(f"| Idle RSS after creating a request context (5 runs) | median {statistics.median(r['rss_kb'] for r in idle)/1024:.1f} MiB (HWM {statistics.median(r['hwm_kb'] for r in idle)/1024:.1f} MiB, {int(idle[0]['threads'])} threads) |")
for conc in (1, 10, 50):
    runs = [run_probe("requests", base + "/small", 2000, conc) for _ in range(3)]
    assert all(r["failed"] == 0 and r["bytes"] == 2000 * 1024 for r in runs), runs
    say(f"| 2000 x 1 KiB GET, {conc} in flight (3 runs) | median {statistics.median(r['req_per_s'] for r in runs):.0f} req/s; peak RSS median {statistics.median(r['hwm_kb'] for r in runs)/1024:.1f} MiB |")
dl = [run_probe("download", base + "/big?mb=512") for _ in range(5)]
assert all(r["ok"] == 1 and r["bytes"] == 512 << 20 for r in dl), dl
say(f"| Stream one 512 MiB body (5 runs) | median {statistics.median(r['mib_per_s'] for r in dl):.0f} MiB/s (min {min(r['mib_per_s'] for r in dl):.0f}); peak RSS median {statistics.median(r['hwm_kb'] for r in dl)/1024:.1f} MiB |")
server.shutdown()
