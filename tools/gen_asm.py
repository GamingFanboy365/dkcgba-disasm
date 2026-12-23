#!/usr/bin/env python3
"""Generate a byte-matching, re-assemblable disassembly of a DKC GBA ROM.

    tools/gen_asm.py <ver>          writes asm/<ver>/*.s and assembles check.s, which takes the data
                                    from the baserom, until the result matches it

Method
  * Recursive descent over Thumb and ARM code from known entry points: crt0 (ARM, 0x08000000),
    every symbol in symbols/<ver>.sym, Thumb function pointers found anywhere in the ROM that
    land on a PUSH, and everything reachable from those (B/BL/Bcc, BX PC veneers,
    `add rX, pc, #1; bx rX` ARM->Thumb switches, odd ROM pointers loaded from literal pools).
  * Literal pools referenced by PC-relative LDR become `.word`; jump tables of the form
    `cmp rN,#K ... ldr rM,=T ... mov pc,rX` become `.word label` tables and are followed.
  * Data that sits between functions is included from data/<ver>/ (see tools/romdata.py). A byte of the
    code area that is neither code, known data nor padding stops the script.
  * Validation loop: anything the assembler rejects (arm7tdmi) or encodes differently is
    replaced by raw `.hword`/`.word` and the build repeats until it is byte-identical.

The output is meant to be regenerated as analysis improves (more symbols -> more names and
more code found). Hand edits belong in symbols/ and docs/, not in asm/.
"""
import hashlib
import os
import re
import subprocess
import sys

from capstone import CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB, Cs

from actors import callbacks
from fields import Fields
from romdata import RomData
from common import CODE_END, REPO_ROOT, ROM_BASE, load, u16, u32
from symbols import read_syms

CODE_LIMIT = CODE_END.get(sys.argv[1] if len(sys.argv) > 1 else "", 0x100000)   # nothing past this is code
CHUNK = 0x10000                 # one .s file per 64 KiB of the code area

THUMB_BAD = {"blx", "cbz", "cbnz", "cpsid", "cpsie", "rev", "rev16", "revsh", "sxth", "sxtb", "uxth",
             "uxtb", "setend", "bkpt", "udf", "yield", "wfe", "wfi", "sev", "nop", "hlt"}
ARM_BAD_PREFIX = ("movw", "movt", "ldrd", "strd", "blx", "clz", "q", "pld", "bkpt", "ldrex", "strex",
                  "v", "mcr", "mrc", "ldc", "stc", "cdp", "udf", "sxt", "uxt", "rev", "smla", "smul",
                  "smla", "smlal", "usat", "ssat", "sel", "pkh", "bfi", "bfc", "ubfx", "sbfx", "rbit",
                  "dmb", "dsb", "isb", "wfi", "wfe", "sev", "yield", "nop", "cps", "srs", "rfe", "setend",
                  "uadd", "usub", "sadd", "ssub", "uqadd", "smmul", "smmla", "usad", "hvc", "smc", "eret",
                  "lda", "stl", "crc", "aes", "sha", "it")
# the sound code's asserts are the permanently undefined ARM instruction 0xE7FFFFFF
ARM_TRAP = 0xE7FFFFFF
THUMB_TRAP = 0xEFFF     # undefined in Thumb (ARMv4T); capstone reads it as the first half of a 32-bit instruction
# SMULL/SMLAL (ARMv4 long multiplies, valid on the ARM7TDMI) share the "smul"/"smla" prefixes of the v5TE forms
ARM_LONG_MUL = re.compile(r"^(smull|smlal)s?(eq|ne|cs|hs|cc|lo|mi|pl|vs|vc|hi|ls|ge|lt|gt|le)?$")
CONDS = ("eq", "ne", "cs", "hs", "cc", "lo", "mi", "pl", "vs", "vc", "hi", "ls", "ge", "lt", "gt", "le", "al")


def is_branch(mn):
    return mn == "b" or (mn.startswith("b") and mn[1:] in CONDS)


class Disasm:
    def __init__(self, ver):
        self.ver = ver
        self.d = load(ver)
        self.th = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
        self.arm = Cs(CS_ARCH_ARM, CS_MODE_ARM)
        self.insn = {}          # offset -> (size, mode, mnemonic, op_str)
        self.words = {}         # offset -> ("lit"|"table"|"trap", value)
        self.labels = {}        # offset -> name
        self.funcs = set()      # offsets of function entries
        self.lit_labels = set() # literal words referenced by PC-relative loads
        self.forced_raw = set() # offsets that must be emitted raw
        self.arm_jumps = {}     # ARM instruction that writes pc -> targets
        self.pending_tables = {}
        self.regions, self.rom_labels = [], {}      # data regions and labels (tools/romdata.py)
        self.fields = None      # structure fields used by each instruction (tools/fields.py)
        self.jump_tables = {}   # offset of a 'mov pc, rN' -> offsets it can go to
        self.thumb_traps = set() # offsets of Thumb 0xEFFF assert traps
        allsyms = read_syms(ver)
        self.data_syms = {a: n for a, n, c in allsyms if c.startswith("data")}   # absolute value -> name
        # "data. size=0x40 ..." gives a data symbol an explicit end, so code may follow it without a symbol
        self.data_ends = set()
        self.sized = []             # (start, end, name) of data symbols with a size: addresses inside read name+offset
        for a, n, c in allsyms:
            m = re.match(r"data\. size=(0x[0-9A-Fa-f]+)", c)
            if m:
                if a >= ROM_BASE:
                    self.data_ends.add(a - ROM_BASE + int(m.group(1), 16))
                self.sized.append((a, a + int(m.group(1), 16), n))
        # 'local.' symbols name an address inside a function (an epilogue or label reached by a long bl used
        # as a goto): emitted as a plain label, never as a function entry
        self.local_syms = {a - ROM_BASE: n for a, n, c in allsyms if c.startswith("local")}
        self.syms = {a - ROM_BASE: n for a, n, c in allsyms
                     if not c.startswith("data") and not c.startswith("local")}
        self.arm_syms = {a - ROM_BASE for a, n, c in allsyms if c.startswith("arm")}
        # a 'local. arm.' symbol is ARM code; local symbols are decoded too (code reached only by a computed jump
        # or a return address), but stay plain labels
        # A local without 'arm' or 'Thumb' in its comment takes the mode of the function it sits in.
        self.local_arm = set()
        owner_arm = False
        for a, n, c in sorted(allsyms):
            if c.startswith("data"):
                continue
            if not c.startswith("local"):
                owner_arm = c.startswith("arm")
                continue
            if " arm" in c[:12] or (owner_arm and "thumb" not in c.lower()):
                self.local_arm.add(a - ROM_BASE)

    # ---------------------------------------------------------------- decoding
    def decode(self, off, mode):
        md = self.th if mode == "t" else self.arm
        size = 2 if mode == "t" else 4
        if off < 0 or off + size > CODE_LIMIT:
            return None
        for i in md.disasm(self.d[off:off + (4 if mode == "t" else 4)], ROM_BASE + off, count=1):
            if mode == "t":
                if i.size == 4 and i.mnemonic != "bl":
                    return None
                if i.mnemonic in THUMB_BAD or i.mnemonic.startswith("it"):
                    return None
            else:
                if i.mnemonic.startswith(ARM_BAD_PREFIX) and not i.mnemonic.startswith(("ldrsb", "ldrsh")) \
                        and not ARM_LONG_MUL.match(i.mnemonic):
                    return None
            return (i.size, mode, i.mnemonic, i.op_str)
        return None

    def explore(self, entries):
        work = list(entries)
        while work:
            off, mode = work.pop()
            while True:
                if off in self.insn or off in self.words:
                    break
                r = self.decode(off, mode)
                if r is None:
                    if mode == "a" and off % 4 == 0 and u32(self.d, off) == ARM_TRAP:
                        self.words[off] = ("trap", ARM_TRAP)          # assert: undefined instruction, no fall-through
                    elif mode == "t" and u16(self.d, off) == THUMB_TRAP:
                        self.thumb_traps.add(off)                     # Thumb assert trap
                    break
                size, _, mn, ops = r
                self.insn[off] = r
                nxt = off + size
                stop = False
                if mode == "t":
                    stop = self.flow_thumb(off, mn, ops, work)
                else:
                    stop = self.flow_arm(off, mn, ops, work)
                if stop:
                    break
                off = nxt

    def target(self, ops):
        m = re.match(r"#(0x[0-9a-f]+|\d+)$", ops.strip())
        return int(m.group(1), 0) - ROM_BASE if m else None

    def add_literal(self, lit, work, mode_hint):
        if lit + 4 > len(self.d) or lit < 0:
            return
        if lit not in self.words:
            self.words[lit] = ("lit", u32(self.d, lit))
        self.lit_labels.add(lit)
        v = u32(self.d, lit)
        if ROM_BASE <= v < ROM_BASE + CODE_LIMIT and v & 1:
            t = (v & ~1) - ROM_BASE
            # odd pointer to PUSH {..,lr} or to a bare BX LR: Thumb function (other leaf functions need a symbol)
            if (u16(self.d, t) & 0xFF00) == 0xB500 or u16(self.d, t) == 0x4770:
                self.funcs.add(t)
                work.append((t, "t"))

    def flow_thumb(self, off, mn, ops, work):
        if mn == "bl":
            t = self.target(ops)
            if t is not None:
                self.funcs.add(t)
                work.append((t, "t"))
            # in very large functions the compiler uses BL as a far jump: alignment padding and a literal pool follow
            return off % 4 == 2 and u16(self.d, off + 4) == 0
        if is_branch(mn):
            t = self.target(ops)
            if t is not None:
                self.labels.setdefault(t, None)
                work.append((t, "t"))
            return mn == "b"
        if mn == "ldr" and "[pc, #" in ops:
            imm = int(ops.split("#")[1].rstrip("]"), 0)
            self.add_literal(((off + 4) & ~3) + imm, work, "t")
            return False
        if mn == "bx":
            ret = self.thumb_return_addr(off)
            if ret is not None:
                self.labels.setdefault(ret, None)
                work.append((ret, "t"))
            self.literal_jump(off - 2, ops.strip(), work)          # ldr rA, =target ; bx rA
            if ops.strip() == "pc":                          # Thumb -> ARM veneer
                a = (off + 4) & ~3
                self.funcs.add(a)
                self.arm_syms.add(a)
                work.append((a, "a"))
            return True
        if mn == "pop" and "pc" in ops:
            return True
        if mn in ("mov", "add") and ops.startswith("pc"):
            self.jump_table(off, work)
            return True
        return False

    def literal_jump(self, at, reg, work):
        """the instruction at 'at' is 'ldr reg, [pc, #n]' and a bx reg follows: the literal is a jump target
        (odd: Thumb, 4-aligned: ARM) and is decoded as a label."""
        p = self.insn.get(at)
        if not p or p[2] != "ldr" or not p[3].startswith(reg + ", [pc, #"):
            return
        imm = int(p[3].split("#")[1].rstrip("]"), 0)
        lit = ((at + 4) & ~3) + imm if p[1] == "t" else at + 8 + imm
        if not 0 <= lit < len(self.d) - 3:
            return
        v = u32(self.d, lit)
        if not ROM_BASE <= v < ROM_BASE + CODE_LIMIT:
            return
        if v & 1:
            self.labels.setdefault((v & ~1) - ROM_BASE, None)
            work.append(((v & ~1) - ROM_BASE, "t"))
        elif not v & 3:
            self.labels.setdefault(v - ROM_BASE, None)
            work.append((v - ROM_BASE, "a"))

    def thumb_return_addr(self, off):
        """bx at off preceded by 'mov rA, pc; adds rA, #k; mov lr, rA' or 'ldr rA, =ret; mov lr, rA' (other
        instructions may sit between mov lr and the bx): the call returns there (Thumb)."""
        for back in range(2, 10, 2):
            r = self.insn.get(off - back)
            if r and r[2] == "mov" and re.match(r"lr, r\d+$", r[3]):
                ra = r[3].split(", ")[1]
                a = self.insn.get(off - back - 2)
                m = self.insn.get(off - back - 4)
                if a and m and a[2] == "adds" and re.match(ra + r", #", a[3]) and m[2] == "mov" and m[3] == ra + ", pc":
                    k = int(a[3].split("#")[1], 0)
                    return ((off - back - 4) + 4 + k) & ~1
                if a and a[2] == "ldr" and a[3].startswith(ra + ", [pc, #"):          # ldr rA, =ret ; mov lr, rA
                    lit = ((off - back - 2 + 4) & ~3) + int(a[3].split("#")[1].rstrip("]"), 0)
                    v = u32(self.d, lit)
                    if ROM_BASE <= v < ROM_BASE + CODE_LIMIT:
                        return (v & ~1) - ROM_BASE
                return None
        return None

    def jump_table(self, off, work):
        """cmp rN,#K ... ldr rM,[pc,#] (=T) ... mov pc, rX  ->  K+1 words at T."""
        k = table = None
        for back in range(2, 34, 2):
            r = self.insn.get(off - back)
            if not r:
                continue
            _, _, mn, ops = r
            if table is None and mn == "ldr" and "[pc, #" in ops:
                imm = int(ops.split("#")[1].rstrip("]"), 0)
                v = u32(self.d, ((off - back + 4) & ~3) + imm)
                if ROM_BASE <= v < ROM_BASE + CODE_LIMIT:
                    table = v - ROM_BASE
            if k is None and mn == "cmp" and re.match(r"r\d+, #", ops):
                k = int(ops.split("#")[1], 0)
        if table is None or k is None or k > 256:
            return
        self.labels.setdefault(table, None)
        for i in range(k + 1):
            w = table + 4 * i
            v = u32(self.d, w)
            if not ROM_BASE <= v < ROM_BASE + CODE_LIMIT:
                break
            self.words[w] = ("table", v)
            t = (v & ~1) - ROM_BASE
            self.jump_tables.setdefault(off, []).append(t)
            self.labels.setdefault(t, None)
            work.append((t, "t"))

    def flow_arm(self, off, mn, ops, work):
        base = mn
        cond_always = not any(mn.endswith(c) for c in CONDS[:-1]) or mn in ("bls",)  # 'bls' etc handled below
        if base in ("bl",) or (base.startswith("bl") and base[2:] in CONDS):
            t = self.target(ops)
            if t is not None:
                self.funcs.add(t)
                self.arm_syms.add(t)
                work.append((t, "a"))
            return False
        if is_branch(base):
            t = self.target(ops)
            if t is not None:
                self.labels.setdefault(t, None)
                work.append((t, "a"))
            return base == "b"
        if base.startswith("ldr") and "[pc, #" in ops:
            m = re.search(r"\[pc, #(-?0x[0-9a-f]+|-?\d+)\]", ops)
            if m:
                self.add_literal(off + 8 + int(m.group(1), 0), work, "a")
            if ops.startswith("pc"):
                if m:
                    v = u32(self.d, off + 8 + int(m.group(1), 0)) if 0 <= off + 8 + int(m.group(1), 0) < len(self.d) - 3 else 0
                    if ROM_BASE <= v < ROM_BASE + CODE_LIMIT and not v & 3:     # ARM jump target (ldr pc, =label)
                        self.labels.setdefault(v - ROM_BASE, None)
                        work.append((v - ROM_BASE, "a"))
                return base == "ldr"
            return False
        if base.startswith("bx"):
            for back in (4, 8):                                       # add lr, pc, #n / mov lr, pc before the call
                p = self.insn.get(off - back)
                if p and p[1] == "a" and p[2] == "add" and p[3].startswith("lr, pc, #"):
                    ret = off - back + 8 + int(p[3].split("#")[1], 0)
                    self.labels.setdefault(ret, None)
                    work.append((ret, "a"))
                    break
                if p and p[1] == "a" and p[2] == "mov" and p[3] == "lr, pc":
                    ret = off - back + 8
                    self.labels.setdefault(ret, None)
                    work.append((ret, "a"))
                    break
            prev = self.insn.get(off - 4)
            reg = ops.strip()
            self.literal_jump(off - 4, reg, work)                   # ldr rA, =target ; bx rA
            if prev and prev[2] == "add" and prev[3].startswith(reg + ", pc, #"):
                imm = int(prev[3].split("#")[1], 0)
                dst = off - 4 + 8 + imm
                if dst & 1:
                    self.funcs.add(dst & ~1)
                    work.append((dst & ~1, "t"))
            return base == "bx"
        if (base in ("pop", "ldm", "ldmia", "ldmfd") or base.startswith(("pop", "ldm"))) and "pc" in ops:
            return base in ("pop", "ldm", "ldmia", "ldmfd")
        if base in ("mov", "movs", "add", "sub") and ops.startswith("pc,"):
            m = re.match(r"pc, pc, #(0x[0-9a-f]+|\d+)$", ops)
            if m and base in ("add", "sub"):                          # add/sub pc, pc, #n: a plain jump
                t = off + 8 + (1 if base == "add" else -1) * int(m.group(1), 0)
                self.labels.setdefault(t, None)
                self.arm_jumps[off] = [t]
                work.append((t, "a"))
            m = re.match(r"pc, \w+, (\w+)$", ops)
            if m and base == "add":                                   # add pc, offset, table: a jump table of offsets
                self.offset_table(off, m.group(1), work)
            return True
        return False

    def offset_table(self, off, reg, work):
        """offsets from the start of the table itself; the first target or the next literal ends it"""
        for back in range(off - 4, off - 28, -4):
            p = self.insn.get(back)
            m = re.match(r"%s, #(\w+)$" % reg, p[3]) if p and p[2] == "adr" else p and re.match(r"%s, pc, #(\w+)$" % reg, p[3])
            if m:
                break
        else:
            self.pending_tables[off] = reg                        # the start of the table is not decoded yet
            return
        self.pending_tables.pop(off, None)
        table = back + 8 + int(m.group(1), 0)
        end = next((e - ROM_BASE for a, e, n in self.sized if a - ROM_BASE == table), table)
        targets = [table + u32(self.d, a) - (u32(self.d, a) >> 31 << 32) for a in range(table, end, 4)]
        for i, t in enumerate(targets):
            self.words[table + 4 * i] = ("offset", t, table)
            self.labels.setdefault(t, None)
            work.append((t, "a"))
        if targets:
            self.labels.setdefault(table, None)
            self.arm_jumps[off] = targets

    def run(self):
        d = self.d
        entries = [(0, "a")]
        for off in self.syms:
            if off < CODE_LIMIT:
                entries.append((off, "a" if off in self.arm_syms else "t"))
                self.funcs.add(off)
        # a ROM data symbol inside the code area covers everything up to the next symbol: pointer-like words found
        # by the scan below that land there are chance matches, not functions
        import bisect
        rom_data = {a - ROM_BASE for a in self.data_syms if ROM_BASE <= a < ROM_BASE + CODE_LIMIT}
        marks = sorted(set(self.syms) | set(self.local_syms) | rom_data | self.data_ends)

        def in_data(t):
            k = bisect.bisect_right(marks, t) - 1
            return k >= 0 and marks[k] in rom_data

        for a in callbacks(self.ver, d):                     # many are a bare BX LR, which the scan below skips
            if a:
                entries.append((a - ROM_BASE, "t"))
                self.funcs.add(a - ROM_BASE)
        for w in range(0, len(d) - 3, 4):                    # Thumb function pointers in data
            v = u32(d, w)
            if v & 1 and ROM_BASE <= v < ROM_BASE + CODE_LIMIT:
                t = (v & ~1) - ROM_BASE
                if (u16(d, t) & 0xFF00) == 0xB500 and not in_data(t):   # PUSH {.., lr}
                    entries.append((t, "t"))
                    self.funcs.add(t)
        # locals go first in the list, so they are decoded last: code that flow reaches keeps its own mode
        entries[:0] = [(off, "a" if off in self.local_arm else "t") for off in sorted(self.local_syms)
                       if off < CODE_LIMIT]
        self.explore(entries)
        for off, reg in list(self.pending_tables.items()):
            entries = []
            self.offset_table(off, reg, entries)
            self.explore(entries)
        self.funcs -= set(self.local_syms)
        for off, name in self.local_syms.items():
            self.labels[off] = name
        # a literal with the plain (even) address of a Thumb function, such as the end of a copied block: it needs the
        # alias label without the Thumb bit
        for kind, v, *_ in list(self.words.values()):
            t = v - ROM_BASE
            if kind == "lit" and not v & 1 and t in self.funcs and t not in self.arm_syms:
                self.labels.setdefault(t, None)

    # ---------------------------------------------------------------- emission
    def data_name(self, v):
        """Name of a data address: a symbol, or symbol+offset inside a sized one."""
        if v in self.data_syms:
            return self.data_syms[v]
        for a, end, n in self.sized:
            if a < v < end:
                return "%s+0x%X" % (n, v - a)
        return None

    def word_name(self, v):
        """How a literal or table word is written: function, label inside the code, data name, or None for a number."""
        t = (v & ~1) - ROM_BASE
        if v - ROM_BASE in self.rom_labels:
            return self.rom_labels[v - ROM_BASE]
        if 0 <= t < CODE_LIMIT and t in self.boundaries:
            if v & 1 and t in self.funcs:
                return self.label_name(t) + "+1"
            if not v & 1 and t in self.funcs and t in self.arm_syms:
                return self.label_name(t)
            if not v & 1 and t in self.labels:
                return self.label_name(t) if t not in self.funcs else "_%08X" % (ROM_BASE + t)
        return (self.fields.data_path(v) if self.fields else None) or self.data_name(v)

    def label_name(self, off):
        if off in self.syms:
            return self.syms[off]
        if off in self.local_syms:
            return self.local_syms[off]
        if off in self.funcs:
            return ("arm_" if off in self.arm_syms else "sub_") + "%08X" % (ROM_BASE + off)
        return "_%08X" % (ROM_BASE + off)

    def is_pad(self, off):
        """a zero (or nop 0x46C0) halfword that 4-aligns what follows a Thumb jump/return: alignment padding"""
        if off % 4 != 2 or off in self.insn or off in self.forced_raw or u16(self.d, off) not in (0, 0x46C0):
            return False
        p = self.insn.get(off - 2)
        if not p or p[1] != "t" or off - 2 in self.forced_raw:
            return False
        mn, ops = p[2], p[3]
        if not (mn in ("bx", "b") or (mn == "pop" and "pc" in ops) or (mn in ("mov", "add") and ops.startswith("pc"))):
            return False
        nxt = off + 2
        return nxt in self.words or nxt in self.insn or nxt in self.funcs or nxt in self.syms

    def layout(self):
        """Walk the code area; return list of items (off, kind, size, payload)."""
        items = []
        for a, n in self.data_syms.items():
            if n == "gSndArmCodeSize":                  # its value is written as a distance, to the label after the code
                end = a - ROM_BASE + 4 + u32(self.d, a - ROM_BASE)
                self.labels.setdefault(end, "_%08X" % (ROM_BASE + end))
        off = 0
        end = max([o + r[0] for o, r in self.insn.items()] + [w + 4 for w in self.words])
        end = (end + 3) & ~3
        self.code_end = end
        raw_start = None
        while off < end:
            if off in self.insn and off not in self.forced_raw:
                size = self.insn[off][0]
                if all((off + k) not in self.words for k in range(size)):
                    if raw_start is not None:
                        items.append((raw_start, "raw", off - raw_start, None))
                        raw_start = None
                    items.append((off, "insn", size, self.insn[off]))
                    off += size
                    continue
            if off in self.words and off % 4 == 0 and off not in self.forced_raw:
                if raw_start is not None:
                    items.append((raw_start, "raw", off - raw_start, None))
                    raw_start = None
                items.append((off, "word", 4, self.words[off]))
                off += 4
                continue
            if self.is_pad(off) or (off in self.thumb_traps and off not in self.insn):
                if raw_start is not None:
                    items.append((raw_start, "raw", off - raw_start, None))
                    raw_start = None
                items.append((off, "pad", 2, u16(self.d, off)))
                off += 2
                continue
            if off in self.forced_raw and off in self.insn:
                if raw_start is not None:
                    items.append((raw_start, "raw", off - raw_start, None))
                    raw_start = None
                items.append((off, "forced", self.insn[off][0], self.insn[off]))
                off += self.insn[off][0]
                continue
            if raw_start is None:
                raw_start = off
            off += 1
        if raw_start is not None:
            items.append((raw_start, "raw", end - raw_start, None))
        # split raw runs at label positions
        wanted = set(self.labels) | self.funcs | self.lit_labels | {x for _, a, b, _ in self.regions for x in (a, b)}
        out = []
        for it in items:
            if it[1] != "raw":
                out.append(it)
                continue
            s, n = it[0], it[2]
            cuts = sorted(x for x in wanted if s < x < s + n)
            prev = s
            for c in cuts + [s + n]:
                if c > prev:
                    out.append((prev, "raw", c - prev, None))
                prev = c
        self.items = out
        self.boundaries = {it[0] for it in out}

    def fmt_insn(self, off, size, mode, mn, ops):
        text = self.plain_insn(off, size, mode, mn, ops)
        name, comment = self.fields.shown(off) if text and self.fields else (None, None)
        if name:
            new = re.sub(r"#(0x[0-9a-f]+|\d+)(\]?)$", lambda m: "#%s%s" % (name, m.group(2)), text)
            if new != text:
                return new
        m = re.match(r"(add|sub) \w+, pc, #(\w+)$", text or "") if mode == "a" else None
        if m:
            t = off + 8 + (1 if m.group(1) == "add" else -1) * int(m.group(2), 0)
            if t in self.boundaries:
                comment = ("to %s" if ops.startswith("pc,") else "=%s") % (self.data_syms.get(ROM_BASE + t) or self.label_name(t))
        if name or comment:
            text += " @ " + (name or comment)
        return text

    def plain_insn(self, off, size, mode, mn, ops):
        if mn in ("bl",) or is_branch(mn) or (mode == "a" and mn.startswith("bl") and mn[2:] in CONDS):
            t = self.target(ops)
            if t is None or t not in self.boundaries:
                return None
            return "%s %s" % (mn, self.label_name(t))
        if mn == "ldr" and "[pc, #" in ops:
            m = re.match(r"(\w+), \[pc, #(-?0x[0-9a-f]+|-?\d+)\]$", ops)
            if m:
                imm = int(m.group(2), 0)
                lit = (((off + 4) & ~3) + imm) if mode == "t" else off + 8 + imm
                if lit in self.boundaries and lit in self.words and lit % 4 == 0 and (mode == "a" or lit > off):
                    v = u32(self.d, lit)
                    shown = self.word_name(v) or "0x%08X" % v
                    return "ldr %s, _%08X @ =%s" % (m.group(1), ROM_BASE + lit, shown)
        if mode == "t" and mn == "add":
            m = re.match(r"(r\d+), sp, \1$", ops)
            if m:
                return "add %s, sp" % m.group(1)
        if mn == "adr":
            m = re.match(r"(\w+), #(-?0x[0-9a-f]+|-?\d+)", ops)
            if not m:
                return None
            imm = int(m.group(2), 0)
            return ("add %s, pc, #%d" % (m.group(1), imm)) if imm >= 0 else ("sub %s, pc, #%d" % (m.group(1), -imm))
        ops = ops.replace("apsr", "cpsr")
        return ("%s %s" % (mn, ops)).strip()

    def emit(self):
        ver = self.ver
        outdir = os.path.join(REPO_ROOT, "asm", ver)
        os.makedirs(outdir, exist_ok=True)
        for f in os.listdir(outdir):
            if f.endswith((".s", ".inc")):
                os.remove(os.path.join(outdir, f))
        baserom = "baserom_%s.gba" % ver
        where = {o: (n, a, b, k) for n, a, b, k in self.regions for o in [a]}
        inside = 0                                      # end of the data region the walk is in
        files = {}
        self.line_map = {}
        mode = None
        for off, kind, size, payload in self.items:
            ch = off // CHUNK
            fname = "code_%02X.s" % ch
            lines = files.setdefault(fname, ["@ %s code area 0x%08X-0x%08X (generated by tools/gen_asm.py)" % (
                ver, ROM_BASE + ch * CHUNK, ROM_BASE + min((ch + 1) * CHUNK, self.code_end))])
            if off in where:
                n, a, b, k = where[off]
                folder = "data/%s/tables" % ver if k in ("table", "header") else "build/%s" % ver
                lines.append('\n\trom_data "%s/%s.s", 0x%X, 0x%X' % (folder, n, a, b - a))
                inside = b
            if off < inside:
                continue
            if kind == "word" and off in self.lit_labels and not (off in self.labels or off in self.funcs or off in self.syms):
                lines.append("_%08X:" % (ROM_BASE + off))
            if off in self.labels or off in self.funcs or off in self.syms:
                name = self.label_name(off)
                if off in self.funcs or off in self.syms:
                    lines.append("")
                    if kind in ("insn", "forced") and payload[1] == "t":
                        lines.append("\tthumb_func_start %s" % name)
                        mode = "t"
                    elif kind in ("insn", "forced"):
                        lines.append("\tarm_func_start %s" % name)
                        mode = "a"
                lines.append("%s:" % name)
                if off in self.labels and name != "_%08X" % (ROM_BASE + off):
                    lines.append("_%08X:" % (ROM_BASE + off))      # plain alias (no Thumb bit) for tables
            if kind == "insn":
                m = payload[1]
                if m != mode:
                    lines.append("\t.%s" % ("thumb" if m == "t" else "arm"))
                    mode = m
                text = self.fmt_insn(off, size, m, payload[2], payload[3])
                if text is None:
                    kind = "forced"
                else:
                    self.line_map[(fname, len(lines) + 1)] = off
                    lines.append("\t%s" % text)
                    continue
            if kind == "pad":
                if payload == THUMB_TRAP:
                    lines.append("\t.hword 0x%04X @ undefined instruction (assert trap)" % payload)
                else:
                    lines.append("\t.hword 0x%04X @ alignment padding" % payload)
                continue
            if kind == "forced":
                if size == 2:
                    lines.append("\t.hword 0x%04X" % u16(self.d, off))
                else:
                    if payload[1] == "t":
                        lines.append("\t.hword 0x%04X, 0x%04X" % (u16(self.d, off), u16(self.d, off + 2)))
                    else:
                        lines.append("\t.word 0x%08X" % u32(self.d, off))
                continue
            if kind == "word":
                v = payload[1]
                t = (v & ~1) - ROM_BASE
                if payload[0] == "offset":
                    lines.append("\t.word %s - _%08X" % (self.label_name(v), ROM_BASE + payload[2]))
                elif payload[0] == "trap":
                    lines.append("\t.word 0x%08X @ undefined instruction (assert trap)" % v)
                elif payload[0] == "table" and 0 <= t < CODE_LIMIT and t in self.boundaries and not v & 1:
                    lines.append("\t.word _%08X" % (ROM_BASE + t))
                elif self.word_name(v):
                    lines.append("\t.word %s" % self.word_name(v))
                else:
                    lines.append("\t.word 0x%08X" % v)
                continue
            if kind == "raw":
                raw = self.d[off:off + size]
                if raw in (b"\xC0\x46", b"\0\0\xA0\xE1"):
                    lines.append("\t%s 0x%X @ nop, skipped by the computed jump before it" % (
                        (".hword", 0x46C0) if size == 2 else (".word", 0xE1A00000)))
                    continue
                if self.data_syms.get(ROM_BASE + off) == "gSndArmCodeSize" and size == 4:
                    end = off + 4 + u32(raw, 0)         # the ARM code that follows
                    lines.append("\trom_label gSndArmCodeSize\n\t.word _%08X - %s" % (ROM_BASE + end, self.label_name(off + 4)))
                    continue
                if any(raw):
                    raise SystemExit("%s: 0x%X-0x%X is neither code nor known data" % (ver, off, off + size))
                lines.append("\t.space %d @ alignment padding" % size)
        for fname, lines in files.items():
            open(os.path.join(outdir, fname), "w").write("\n".join(lines) + "\n")
        with open(os.path.join(outdir, "data_syms.inc"), "w") as f:
            f.write("@ RAM symbols for %s (from symbols/%s.sym)\n" % (ver, ver))
            for v, n in sorted(self.data_syms.items()):
                if v < ROM_BASE:
                    f.write("\t.set %s, 0x%08X\n" % (n, v))
        with open(os.path.join(outdir, "rom_syms.inc"), "w") as f:
            f.write("@ where the data labels are in the original ROM, for check.s\n")
            for v, n in sorted(self.rom_labels.items()):
                f.write("\t.set %s, 0x%08X\n" % (n, ROM_BASE + v))
        with open(os.path.join(outdir, "rom_labels.txt"), "w") as f:
            f.write("# for tools/split.py: functions that data can point to\n")
            for o in sorted(self.funcs):
                f.write("code %X %s\n" % (o, self.label_name(o)))
        with open(os.path.join(outdir, "structs.inc"), "w") as f:
            f.write("@ structure fields for %s (from symbols/structs.txt)\n" % ver)
            f.write("\n".join(self.fields.equates() if self.fields else []) + "\n")
        # rom.s is the real thing. check.s takes the data from the ROM, to prove the code without data/
        for name in ("rom.s", "check.s"):
            check = name == "check.s"
            rom = ["@ %s ROM (generated by tools/gen_asm.py)" % ver, '\t.include "asm/macros.inc"',
                   '\t.include "asm/%s/data_syms.inc"' % ver, '\t.include "asm/%s/structs.inc"' % ver]
            rom += ["\t.macro rom_data file, offset, size", '\t.incbin "%s", \\offset, \\size' % baserom if check else '\t.include "\\file"', "\t.endm"]
            # check.s has the place of this label already, from rom_syms.inc
            rom += ["\t.macro rom_label name", "" if check else "\\name:", "\t.endm"]
            if check:
                rom.append('\t.include "asm/%s/rom_syms.inc"' % ver)
            rom += ["\t.syntax unified", "\t.section .text", "\t.arm"]
            rom += ['\t.include "asm/%s/%s"' % (ver, fname) for fname in sorted(files)]
            if check:
                rom.append('\t.incbin "%s", 0x%X' % (baserom, self.code_end))
            else:
                for n, x, _, k in self.regions:
                    if x >= self.code_end and k != "leftover":
                        rom.append('\t.include "%s/%s.s"' % ("data/%s/tables" % ver if k == "table" else "build/%s" % ver, n))
            open(os.path.join(outdir, name), "w").write("\n".join(rom) + "\n")

    # ---------------------------------------------------------------- build / verify
    def build(self):
        os.makedirs(os.path.join(REPO_ROOT, "build"), exist_ok=True)
        obj = os.path.join(REPO_ROOT, "build", self.ver + "_check.o")
        elf = os.path.join(REPO_ROOT, "build", self.ver + "_check.elf")
        out = os.path.join(REPO_ROOT, "build", self.ver + "_check.gba")
        r = subprocess.run(["arm-none-eabi-as", "-mcpu=arm7tdmi", "-I", REPO_ROOT, "-o", obj,
                            os.path.join("asm", self.ver, "check.s")], cwd=REPO_ROOT, capture_output=True, text=True)
        errs = []
        for line in r.stderr.splitlines():
            m = re.match(r"asm/\w+/(code_\w+\.s):(\d+): Error: (.*)", line)
            if m:
                errs.append((m.group(1), int(m.group(2)), m.group(3)))
        if r.returncode != 0:
            return errs, None
        subprocess.run(["arm-none-eabi-ld", "-Ttext=0x08000000", "-o", elf, obj], check=True, cwd=REPO_ROOT)
        subprocess.run(["arm-none-eabi-objcopy", "-O", "binary", elf, out], check=True, cwd=REPO_ROOT)
        return [], open(out, "rb").read()


def main():
    ver = sys.argv[1]
    g = Disasm(ver)
    g.run()
    g.fields = Fields(g).analyse()
    data = RomData(ver, {o: g.label_name(o) for o in g.funcs})
    g.regions, g.rom_labels = data.regions, data.label
    data_bytes = sum(b - a for _, a, b, _ in g.regions if b <= CODE_END[ver])
    for it in range(12):
        g.layout()
        g.emit()
        errs, data = g.build()
        if errs:
            n = 0
            # an instruction gas rejects emits nothing, so later label offsets shift and error too:
            # fix root causes first, offset errors only when nothing else is left
            root = [e for e in errs if "invalid offset" not in e[2] and "out of range" not in e[2]]
            for e in (root or errs):
                key = (e[0], e[1])
                off = g.line_map.get(key)
                if off is not None:
                    g.forced_raw.add(off)
                    n += 1
            print("pass %d: %d assembler errors -> %d instructions made raw" % (it, len(errs), n))
            if n == 0:
                print("unmapped errors, giving up"); return 1
            continue
        if data == g.d:
            break
        bad = set()
        for off, kind, size, payload in g.items:
            if g.d[off:off + size] != data[off:off + size]:
                bad.add(off)
        print("pass %d: %d items mismatch -> raw" % (it, len(bad)))
        if len(data) != len(g.d) and not bad:
            print("size mismatch %d vs %d" % (len(data), len(g.d))); return 1
        if bad <= g.forced_raw:
            print("cannot fix 0x%X" % min(bad)); return 1
        g.forced_raw |= bad
    else:
        print("did not converge"); return 1
    ok = hashlib.sha1(data).hexdigest() == hashlib.sha1(g.d).hexdigest()
    ninsn = sum(1 for it in g.items if it[1] == "insn")
    nraw_insn = sum(1 for it in g.items if it[1] == "forced")
    # padding, nops and the size word that write() put down count too; it stops at any byte it cannot explain
    in_data = lambda off: any(a <= off < b for _, a, b, _ in g.regions)
    code_bytes = sum(it[2] for it in g.items if it[1] != "raw" or not in_data(it[0]))
    print("%s: %s  sha1 %s" % (ver, "MATCH" if ok else "MISMATCH", hashlib.sha1(data).hexdigest()))
    import json
    outdir = os.path.join(REPO_ROOT, "asm", ver)
    with open(os.path.join(outdir, "functions.txt"), "w") as f:
        f.write("# functions found by tools/gen_asm.py (address, mode, label)\n")
        for off in sorted(g.funcs):
            if off in g.boundaries:
                f.write("%08X %s %s\n" % (ROM_BASE + off, "arm" if off in g.arm_syms else "thumb", g.label_name(off)))
    # distinct RAM addresses the code refers to, and how many of them have a name
    ram = {it[3][1] for it in g.items if it[1] == "word" and 0x02000000 <= it[3][1] < 0x03008000
           and (it[3][1] < 0x02040000 or it[3][1] >= 0x03000000)}
    # the same for ROM addresses outside pointer tables
    rom = {it[3][1] for it in g.items if it[1] == "word" and it[3][0] == "lit"
           and ROM_BASE + 0xC0 <= it[3][1] < ROM_BASE + len(g.d)}
    json.dump({"match": ok, "ram_refs": len(ram), "ram_named": sum(1 for a in ram if g.data_name(a)),
               "rom_refs": len(rom), "rom_named": sum(1 for a in rom if g.word_name(a)), "code_area": g.code_end, "field_refs": g.fields.total()[1],
               "field_named": g.fields.total()[0], "instructions": ninsn, "raw_instructions": nraw_insn,
               "functions": len([o for o in g.funcs if o in g.boundaries]),
               "decoded_bytes": code_bytes, "data_bytes": data_bytes}, open(os.path.join(outdir, "stats.json"), "w"), indent=1)
    print("  code area 0x%X bytes: %d instructions (+%d emitted raw), %d literal/table words, "
          "%d functions; %.1f%% of the code area decoded" % (
              g.code_end, ninsn, nraw_insn, sum(1 for it in g.items if it[1] == "word"),
              len(g.funcs), 100.0 * code_bytes / g.code_end))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
