"""Puts converted data into 16 KB ROM banks and writes the source files that the assembler reads."""
import os


class Packer:
    def __init__(self, first=2):
        self.banks, self.first, self.names, self.closed = [], first, [], set()

    def bank(self, closed=True):
        """a fresh bank. closed: only for data that asks for it by number"""
        self.banks.append(bytearray())
        if closed:
            self.closed.add(len(self.banks) - 1)
        return len(self.banks) - 1

    def add(self, blob, align=1, name=None, own=None):
        """(bank, address) of the blob. own: put it into this bank, which must have room"""
        def at(b):
            return -(-len(b) // align) * align
        assert len(blob) <= 0x4000, (name, len(blob))
        if own is None:
            own = next((i for i, b in enumerate(self.banks) if i not in self.closed and at(b) + len(blob) <= 0x4000), None)
            own = self.bank(False) if own is None else own
        b = self.banks[own]
        p = at(b)
        assert p + len(blob) <= 0x4000, (name, "bank is full")
        b += bytes(p - len(b)) + blob
        where = (own + self.first, 0x4000 + p)
        if name:
            self.names.append((name,) + where)
        return where

    def at(self, name):
        """(bank, address) of something with a name"""
        return next((b - self.first, a) for n, b, a in self.names if n == name)

    def write(self, folder, equs):
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "data.inc"), "w") as f:
            f.write("; written by tools/convert.py\n")
            for n, b, a in self.names:
                f.write("DEF %s_BANK EQU %d\nDEF %s EQU $%04X\n" % (n, b, n, a))
            for n, v in equs:
                f.write("DEF %s EQU %d\n" % (n, v))
        with open(os.path.join(folder, "data.asm"), "w") as f:
            f.write("; written by tools/convert.py\n")
            for i, b in enumerate(self.banks):
                with open(os.path.join(folder, "bank%02d.bin" % (i + self.first)), "wb") as g:
                    g.write(b)
                f.write('SECTION "data %d", ROMX[$4000], BANK[%d]\n    INCBIN "bank%02d.bin"\n' % (i + self.first, i + self.first, i + self.first))
