#!/usr/bin/env python3
"""Entry for make.fun: One Image - A Friendly Robot Trying to Bake Bread.

A tiny, earnest kitchen robot, dusted in flour with a floury handprint on
its forehead and a chef hat tipped sideways, proudly hoists a hilariously
lopsided sourdough loaf - one end plump and round, the other drooping -
high overhead with one arm while it teeters on one foot, cheeks glowing.

The shipped picture (entry.jpg, 1024x1024) is validated against the gate
limits with pure-stdlib JPEG parsing, then written byte-for-byte to
/output/entry.png. The gate accepts a whole PNG or JPEG at that path, at
most 1 MiB and exactly 1024 by 1024 pixels. Output is deterministic: the
same shipped bytes every run, no clock, no randomness, no network.
"""

import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(HERE, "entry.jpg")
DESTINATION = "/output/entry.png"
MAX_BYTES = 1024 * 1024  # 1 MiB gate cap
EXPECTED = (1024, 1024)

# JPEG Start-Of-Frame markers that carry image dimensions (all except
# DHT/JPG/DAC, which are 0xC4, 0xC8, 0xCC).
SOF_MARKERS = {
    0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
    0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF,
}


def jpeg_dimensions(data):
    """Return (width, height) parsed from the first SOF segment."""
    if len(data) < 4 or data[0] != 0xFF or data[1] != 0xD8:
        raise ValueError("entry.jpg is not a JPEG (missing SOI marker)")
    pos = 2
    while pos + 4 <= len(data):
        if data[pos] != 0xFF:
            raise ValueError(f"corrupt JPEG: expected marker at {pos}")
        marker = data[pos + 1]
        # Skip padding 0xFF bytes before the real marker code.
        while marker == 0xFF and pos + 2 < len(data):
            pos += 1
            marker = data[pos + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            pos += 2  # standalone markers carry no length field
            continue
        if marker == 0xD9:
            break  # end of image reached without a frame header
        length = struct.unpack(">H", data[pos + 2:pos + 4])[0]
        if length < 2 or pos + 2 + length > len(data):
            raise ValueError("corrupt JPEG: segment overruns the file")
        if marker in SOF_MARKERS:
            # Segment body: precision(1), height(2), width(2), ...
            height, width = struct.unpack(
                ">HH", data[pos + 5:pos + 9])
            return width, height
        if marker == 0xDA:
            break  # scan data starts; frame header should have come first
        pos += 2 + length
    raise ValueError("entry.jpg has no JPEG frame header (SOF segment)")


def main():
    with open(SOURCE, "rb") as handle:
        data = handle.read()

    if not data:
        raise SystemExit("entry.jpg is empty")
    if len(data) > MAX_BYTES:
        raise SystemExit(
            f"entry.jpg is {len(data)} bytes, over the 1 MiB gate cap")

    width, height = jpeg_dimensions(data)
    if (width, height) != EXPECTED:
        raise SystemExit(
            f"entry.jpg is {width}x{height}, gate wants 1024x1024")
    if data[-2:] != b"\xff\xd9":
        raise SystemExit("entry.jpg is truncated (missing EOI marker)")

    # Write to a sibling temp file and rename, so /output/entry.png is
    # never a half-written picture if the run is interrupted.
    out_dir = os.path.dirname(DESTINATION)
    os.makedirs(out_dir, exist_ok=True)
    tmp_path = os.path.join(out_dir, ".entry.png.tmp")
    with open(tmp_path, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp_path, DESTINATION)

    print(f"wrote {DESTINATION}: {width}x{height}, {len(data)} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
