#!/usr/bin/env python3
"""Pack and unpack the compressed data in the ROM. The work is done by tools/codec.c, compiled into build/ when needed (cc)."""
import ctypes
import os
import subprocess

from common import REPO_ROOT, u32

METHODS = {"stored": 0x00, "lz": 0x10, "huffman": 0x28, "rle": 0x30, "in_place": 0x40}
NAMES = {v: k for k, v in METHODS.items()}


def _load():
    src, lib = os.path.join(REPO_ROOT, "tools", "codec.c"), os.path.join(REPO_ROOT, "build", "codec.so")
    if not os.path.exists(lib) or os.path.getmtime(lib) < os.path.getmtime(src):
        os.makedirs(os.path.dirname(lib), exist_ok=True)
        tmp = "%s.%d" % (lib, os.getpid())
        subprocess.run([os.environ.get("CC", "cc"), "-O2", "-shared", "-fPIC", "-o", tmp, src], check=True)
        os.replace(tmp, lib)
    return ctypes.CDLL(lib)


_lib = _load()


def pack(data, method):
    """data with its 4-byte header, padded to a multiple of 4"""
    n = len(data)
    if n >= 1 << 24:
        raise ValueError("more than 16 MB")
    if method in ("stored", "in_place"):
        return (METHODS[method] | n << 8).to_bytes(4, "little") + data + bytes(-n % 4)
    buf = ctypes.create_string_buffer(2 * n + 1024)
    size = {"lz": _lib.lz_pack, "rle": _lib.rle_pack, "huffman": _lib.huff_pack}[method](bytes(data), n, buf)
    if not size:
        raise ValueError("%s cannot hold this data" % method)
    return buf.raw[:size]


def unpack(d, off=0):
    """(data, method name, bytes used)"""
    head, n = d[off], u32(d, off) >> 8
    if head & 0xF0 in (0x00, 0x40):
        return bytes(d[off + 4:off + 4 + n]), NAMES[head & 0xF0], n + 7 & ~3
    buf, src = ctypes.create_string_buffer(n + 1), bytes(d[off:off + 2 * n + 1024])
    used = _lib.unpack(src, len(src), buf)
    if not used:
        raise ValueError("damaged data at 0x%X" % off)
    return buf.raw[:n], NAMES[head], used
