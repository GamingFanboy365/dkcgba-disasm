"""Shared helpers for the DKC GBA tools."""
import hashlib
import os
import struct

ROM_BASE = 0x08000000

# sha1 -> (short id, description)
KNOWN_ROMS = {
    "fcc62356a3b7157ca7dda1398c9bf1af1dd31265": ("us", "Donkey Kong Country (USA)            A5NE"),
    "8995f0be99a9cff66474a8975b8499bd69fb4c45": ("eu", "Donkey Kong Country (Europe, 5 lang) A5NP"),
    "fca4288a99046dfd7dd193ee9f4f8114e3758fcd": ("jp", "Super Donkey Kong (Japan)            A5NJ"),
}

VERSIONS = ("us", "eu", "jp")

# end of the code area (first byte of the developer-string pool that follows it)
CODE_END = {"us": 0x99FC0, "eu": 0x9ACD8, "jp": 0x9AA34}

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def baserom_path(ver):
    return os.path.join(REPO_ROOT, "baserom_%s.gba" % ver)


def load(ver_or_path):
    """Load a ROM by version id ('us'/'eu'/'jp') or by file path."""
    path = ver_or_path
    if ver_or_path in VERSIONS:
        path = baserom_path(ver_or_path)
    with open(path, "rb") as f:
        return f.read()


def identify(data):
    return KNOWN_ROMS.get(hashlib.sha1(data).hexdigest())


def u16(d, off):
    return struct.unpack_from("<H", d, off)[0]


def u32(d, off):
    return struct.unpack_from("<I", d, off)[0]


def cstr(d, off):
    end = d.find(b"\0", off)
    return d[off:end].decode("latin1")


def is_rom_ptr(v):
    return ROM_BASE <= v < ROM_BASE + 0x800000
