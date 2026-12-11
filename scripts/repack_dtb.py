#!/usr/bin/env python3
"""
Repack a UniXNU/Mu-Silicium Android boot.img, replacing the appended DTB in
the kernel section with a new one (e.g. Meizu 16T instead of cepheus).

Boot image layout (Resources/Configs/cepheus.toml):
  header (page_size bytes, Android bootimg v1)
  kernel  = gzip(BootShim + UEFI FD) || <appended FDT blob>   ; padded to page
  ramdisk = "dummy" (5 bytes)                                  ; padded to page
  [second, dtb section unused]

The appended FDT is found by scanning the kernel section for the big-endian
DTB magic 0xd00dfeed. Everything before it is the gzip firmware stream and is
preserved byte-for-byte; everything from the magic to kernel_size is the old
DTB and is replaced by the supplied new DTB.

Usage:
  python3 repack_dtb.py <input.img> <new.dtb> <output.img>
"""
import struct
import sys

DTB_MAGIC = b"\xd0\x0d\xfe\xed"


def align(x: int, page: int) -> int:
    return ((x + page - 1) // page) * page


def main() -> int:
    if len(sys.argv) != 4:
        print("usage: repack_dtb.py <input.img> <new.dtb> <output.img>", file=sys.stderr)
        return 2
    inp, dtb_path, out = sys.argv[1], sys.argv[2], sys.argv[3]

    img = open(inp, "rb").read()
    new_dtb = open(dtb_path, "rb").read()

    if img[:8] != b"ANDROID!":
        print("error: not an Android boot image", file=sys.stderr)
        return 1
    if new_dtb[:4] != DTB_MAGIC:
        print("error: new DTB has no fdt magic", file=sys.stderr)
        return 1

    # Android bootimg v0 header fields (offsets from 8)
    (kernel_size, kernel_addr, ramdisk_size, ramdisk_addr,
     second_size, second_addr, tags_addr, page_size) = struct.unpack("<8I", img[8:40])
    header_version = struct.unpack("<I", img[40:44])[0]
    if page_size <= 0:
        print("error: invalid page size", file=sys.stderr)
        return 1
    if header_version < 1:
        print("warning: header version %d (expected >=1)" % header_version, file=sys.stderr)

    header = img[:page_size]
    kernel = img[page_size:page_size + kernel_size]

    off = kernel.find(DTB_MAGIC)
    if off < 0:
        print("error: no appended DTB found in kernel section", file=sys.stderr)
        return 1
    old_size = int.from_bytes(kernel[off + 4:off + 8], "big")
    if off + old_size > len(kernel):
        print("error: old DTB size out of range", file=sys.stderr)
        return 1

    gz = kernel[:off]          # preserve firmware stream byte-for-byte
    new_kernel = gz + new_dtb

    # Rebuild sections with page alignment.
    kernel_pad = align(len(new_kernel), page_size)
    ramdisk_start = page_size + kernel_pad
    ramdisk = img[ramdisk_start:ramdisk_start + ramdisk_size]
    if len(ramdisk) != ramdisk_size:
        print("error: ramdisk section truncated", file=sys.stderr)
        return 1
    ramdisk_pad = align(len(ramdisk), page_size)
    second_start = ramdisk_start + ramdisk_pad
    second = img[second_start:second_start + second_size] if second_size else b""

    outimg = bytearray(header)
    # write new kernel_size (field 0 at offset 8)
    struct.pack_into("<I", outimg, 8, len(new_kernel))
    outimg += new_kernel
    outimg += b"\x00" * (kernel_pad - len(new_kernel))
    outimg += ramdisk
    outimg += b"\x00" * (ramdisk_pad - len(ramdisk))
    outimg += second

    open(out, "wb").write(outimg)
    print("repacked: old DTB %d bytes -> new DTB %d bytes" % (old_size, len(new_dtb)))
    print("kernel %d -> %d bytes; image %d -> %d bytes"
          % (kernel_size, len(new_kernel), len(img), len(outimg)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
