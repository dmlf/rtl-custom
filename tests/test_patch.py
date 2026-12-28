#!/usr/bin/env python3
"""usage: test_patch.py [official.bin]   (without the official file, only the refusals are tested)"""
import hashlib, subprocess, sys, tempfile
from pathlib import Path
R = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R))
import patch
ko = 0
def ck(name, ok):
    global ko; ko += not ok; print('ok   ' if ok else 'FAIL ', name)
def run(*a): return subprocess.run([sys.executable, str(R / 'patch.py')] + [str(x) for x in a], capture_output=True, text=True)
ck('operations', patch.apply(b'abcdef', [[0, 'zero', 2], [2, 'copy', 0, 2], [5, 'hex', '7a']]) == b'\0\0abez')
for bad in ([5, 'zero', 2], [5, 'hex', '0000'], [-1, 'zero', 1]):
    try: patch.apply(b'abcdef', [bad]); ck('out of range %r' % bad, False)
    except ValueError: ck('out of range %r' % bad, True)
with tempfile.TemporaryDirectory() as t:
    t = Path(t); f = t / 'x.bin'; f.write_bytes(b'nope')
    r = run(f, t / 'o.bin'); ck('unknown file refused', r.returncode == 1 and not (t / 'o.bin').exists())
    ck('missing file', run(t / 'none.bin').returncode == 1)
    if len(sys.argv) > 1:
        src = Path(sys.argv[1]).read_bytes(); g = t / 'official file.bin'; g.write_bytes(src)
        r = run(g); out = [p for p in t.iterdir() if 'custom' in p.name]
        ck('official file patched', r.returncode == 0 and len(out) == 1 and hashlib.sha256(out[0].read_bytes()).hexdigest() in r.stdout)
        ck('input untouched', g.read_bytes() == src)
        ck('no overwrite', run(g).returncode == 1); ck('already patched', 'already patched' in run(out[0], t / 'z.bin').stdout)
        b = bytearray(src); b[1000] ^= 1; f.write_bytes(b); ck('one changed bit refused', run(f, t / 'z.bin').returncode == 1 and not (t / 'z.bin').exists())
print(ko, 'failure(s)'); sys.exit(bool(ko))
