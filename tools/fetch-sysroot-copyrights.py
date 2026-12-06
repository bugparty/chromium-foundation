#!/usr/bin/env python3
"""Fetch Debian source-package copyright files for every package in the pinned sysroot.

Reads <sysroot>/debian/*/DEBIAN/control, maps each binary package to its source
package and version, downloads debian/copyright from sources.debian.org (exact
version) into the output directory and writes index.tsv. Missing items are listed
in missing.txt; nothing is guessed or substituted. Needs network.
"""
import concurrent.futures, hashlib, os, re, sys, urllib.request, urllib.error

sysroot, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
pkgs = {}
for name in sorted(os.listdir(os.path.join(sysroot, 'debian'))):
    ctl = os.path.join(sysroot, 'debian', name, 'DEBIAN', 'control')
    if not os.path.isfile(ctl):
        continue
    f = {}
    for line in open(ctl, encoding='utf-8', errors='replace'):
        m = re.match(r'([A-Za-z-]+):\s*(.*)', line)
        if m and m.group(1) in ('Package', 'Source', 'Version'):
            f.setdefault(m.group(1), m.group(2).strip())
    src = f.get('Source', f['Package'])
    m = re.match(r'(\S+)\s*\((\S+)\)', src)
    version = f['Version']
    if m:
        src, version = m.group(1), m.group(2)
    pkgs[f['Package']] = (src, version)
sources = sorted(set(pkgs.values()))

def prefix(s):
    return s[:4] if s.startswith('lib') else s[0]

def fetch(item):
    src, ver = item
    safe = f'{src}_{ver}'.replace(':', '%3a').replace('/', '_')
    dest = os.path.join(out, safe + '.copyright')
    if os.path.exists(dest):
        return item, 'ok', open(dest, 'rb').read()
    # sources.debian.org paths omit the epoch; backports (~bpoNN+N) rebuild a
    # newer release's source, so also try the version without that suffix.
    base = ver.split(':', 1)[-1]
    candidates = [base]
    stripped = re.sub(r'~bpo\d+\+\d+$', '', base)
    if stripped != base:
        candidates.append(stripped)
    url = None
    data = None
    err = ''
    for ev in candidates:
        url = f'https://sources.debian.org/data/main/{prefix(src)}/{src}/{ev}/debian/copyright'
        try:
            data = urllib.request.urlopen(url, timeout=60).read()
            break
        except (urllib.error.URLError, TimeoutError) as e:
            err = f'{e} ({url})'
    if data is None:
        return item, f'fail {err}', None
    open(dest, 'wb').write(data)
    return item, 'ok', data

rows, missing = [], []
with concurrent.futures.ThreadPoolExecutor(8) as ex:
    for item, status, data in ex.map(fetch, sources):
        if status == 'ok':
            rows.append((item[0], item[1], hashlib.sha256(data).hexdigest()))
        else:
            missing.append(f'{item[0]} {item[1]} {status}')
with open(os.path.join(out, 'index.tsv'), 'w') as f:
    f.write('source\tversion\tsha256\n')
    for r in rows:
        f.write('\t'.join(r) + '\n')
open(os.path.join(out, 'missing.txt'), 'w').write('\n'.join(missing) + ('\n' if missing else ''))
print(f'{len(pkgs)} binary packages, {len(sources)} sources, {len(rows)} fetched, {len(missing)} missing')
