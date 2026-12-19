#!/usr/bin/env python3
"""Generate src/assets/gbk_table.bin (zlib-compressed <IH pairs GBK code -> Unicode).

Run on a host whose Python has the gbk codec (any normal desktop Python):
    python3 packaging/gen-gbk-table.py

The picker reads this table from src/assets/gbk_table.bin, which is also what
build-package.sh bundles and check.sh verifies — keep this path in sync.
"""
import os
import struct
import zlib

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "assets", "gbk_table.bin")

pairs = {}
for lead in range(0x81, 0xFF):
    for trail in range(0x40, 0xFF):
        if trail == 0x7F:
            continue
        try:
            ch = bytes([lead, trail]).decode("gbk")
        except Exception:
            continue
        if len(ch) == 1:
            pairs[(lead << 8) | trail] = ord(ch)

keys = sorted(pairs)
blob = b"".join(struct.pack("<IH", k, pairs[k]) for k in keys)
data = zlib.compress(blob, 9)
with open(OUT, "wb") as fh:
    fh.write(data)
print("wrote %s (%d bytes, %d pairs)" % (OUT, len(data), len(keys)))
