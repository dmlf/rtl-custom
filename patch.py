#!/usr/bin/env python3
"""RTL Custom - patches YOUR copy of the official firmware. No firmware is included here.

usage: python3 patch.py official.bin [output.bin]

Works offline and only on files: it never talks to the switch and never flashes anything.
The input must be the exact supported file (SHA-256) and the output is checked the same way
before being written, so everyone gets the very image that was tested.
"""
import hashlib, json, sys
from pathlib import Path

def apply(src, ops):
    """[offset, 'zero', length] | [offset, 'copy', source offset, length] | [offset, 'hex', data]"""
    out = bytearray(src)
    for o in ops:
        at, kind = o[0], o[1]
        if kind == 'zero': new = bytes(o[2])
        elif kind == 'copy': new = src[o[2]:o[2] + o[3]]
        elif kind == 'hex': new = bytes.fromhex(o[2])
        else: raise ValueError('unknown operation: %r' % kind)
        if at < 0 or at + len(new) > len(src): raise ValueError('operation outside of the file')
        out[at:at + len(new)] = new
    return bytes(out)

def main(argv):
    if len(argv) not in (2, 3) or argv[1].startswith('-'):
        print(__doc__); return 2
    inp = Path(argv[1])
    try: src = inp.read_bytes()
    except OSError as e:
        print('ERROR: cannot read the input: %s' % e); return 1
    sha = hashlib.sha256(src).hexdigest()
    known = [json.loads(p.read_text(encoding='utf-8')) for p in sorted((Path(__file__).resolve().parent / 'patches').glob('*.json'))]
    if any(p['output_sha256'] == sha for p in known):
        print('This file is already patched. Nothing to do.'); return 1
    match = [p for p in known if p['input_sha256'] == sha]
    if not match:
        print('ERROR: unsupported file, nothing written.\n  got       %s (%d bytes)' % (sha, len(src)))
        for p in known: print('  supported %s  %s' % (p['input_sha256'], p['input_name']))
        return 1
    p = match[-1]
    out = Path(argv[2]) if len(argv) == 3 else inp.with_name(p['output_name'])
    if out.exists():
        print('ERROR: %s already exists, nothing written.' % out); return 1
    new = apply(src, p['ops']); got = hashlib.sha256(new).hexdigest()
    if got != p['output_sha256']:
        print('ERROR: wrong result, nothing written.\n  got      %s\n  expected %s' % (got, p['output_sha256'])); return 1
    try: out.write_bytes(new)
    except OSError as e:
        print('ERROR: cannot write the output: %s' % e); return 1
    if out.read_bytes() != new:
        print('ERROR: %s was not written correctly, do NOT use it.' % out); return 1
    print('OK: %s\n  version %s\n  SHA-256 %s\nRead the README before flashing.' % (out, p['version'], got)); return 0

if __name__ == '__main__': sys.exit(main(sys.argv))
