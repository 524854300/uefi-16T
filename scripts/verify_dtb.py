#!/usr/bin/env python3
"""Verify that a boot.img carries the expected appended DTB."""
import struct
import sys

DTB_MAGIC = b"\xd0\x0d\xfe\xed"


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: verify_dtb.py <boot.img> <expected.dtb>", file=sys.stderr)
        return 2
    img = open(sys.argv[1], "rb").read()
    expected = open(sys.argv[2], "rb").read()

    (kernel_size, _, _, _, _, _, _, page_size) = struct.unpack("<8I", img[8:40])
    kernel = img[page_size:page_size + kernel_size]
    off = kernel.find(DTB_MAGIC)
    if off < 0:
        print("FAIL: no DTB in kernel section")
        return 1
    size = int.from_bytes(kernel[off + 4:off + 8], "big")
    actual = kernel[off:off + size]

    import hashlib
    ok = actual == expected
    print("DTB in image : %d bytes @ kernel+0x%x" % (size, off))
    print("expected DTB : %d bytes" % len(expected))
    print("sha256 image :", hashlib.sha256(actual).hexdigest())
    print("sha256 expect:", hashlib.sha256(expected).hexdigest())
    print("MATCH:", ok)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
