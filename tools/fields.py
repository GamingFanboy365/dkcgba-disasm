#!/usr/bin/env python3
"""Works out which structure a register points to, so the source can print field names.

Used by tools/gen_asm.py. As a script it lists what the code does with a structure:

  tools/fields.py <ver>                  coverage per structure
  tools/fields.py <ver> <struct> [...]   every offset the code touches, with its name and the functions that use it

Structures are declared in symbols/structs.txt (see the head of that file). Every function is followed instruction by
instruction with a type for each register. Types start at

  * RAM symbols: "global gCamera Camera" or, for a pointer, "global gActors Actor*"
  * the callbacks of the actor classes: the first argument is an actor whose +0x98 is that class's own data
  * state functions stored at actor +0x48, called with the actor and its data
  * fields that are declared as pointers
  * archive entries, by the type passed to the loading functions
  * heap blocks ("alloc") and fixed addresses ("register")

and spread through calls, both arguments and results. A register whose type is not certain gets none, and the source
keeps the plain number there.
"""
import os
import fnmatch
import re
import sys
from math import gcd
from collections import Counter, defaultdict

from common import REPO_ROOT, ROM_BASE, u16, u32

STRUCTS = os.path.join(REPO_ROOT, "symbols", "structs.txt")
SIZES = {"u8": 1, "s8": 1, "u16": 2, "s16": 2, "u32": 4, "s32": 4, "u64": 8, "func": 4, "ptr": 4}
CONDS = "eq ne hs lo mi pl vs vc hi ls ge lt gt le".split()


# -------------------------------------------------------------------- declarations
class Field:
    __slots__ = ("off", "type", "name", "count", "size", "note")

    def __init__(self, off, typ, name, count, size, note):
        self.off, self.type, self.name, self.count, self.size, self.note = off, typ, name, count, size, note


class Struct:
    def __init__(self, name, size, note=""):
        self.name, self.size, self.note, self.fields, self.auto = name, size, note, {}, False
        self.chain = False                  # records of varying length, one after the other


class Decls:
    """symbols/structs.txt for one version."""

    def __init__(self, ver, path=STRUCTS):
        self.structs, self.globals, self.classes, self.args, self.returns, self.placements = {}, {}, {}, {}, {}, {}
        self.allocs, self.registers, self.casts = defaultdict(list), {}, []
        self.uses = defaultdict(list)
        cur = None
        for num, line in enumerate(open(path), 1):
            body, _, note = line.rstrip("\n").partition(";")
            w = body.split()
            if not w or w[0].startswith("#"):
                continue
            only = [x for x in w if x.startswith("@")]             # "@eu,jp": this line is for these versions only
            w = [x for x in w if not x.startswith("@")]
            if only and ver not in only[0][1:].split(","):
                continue
            try:
                if w[0] == "struct":
                    cur, shift = Struct(w[1], int(w[2], 16), note.strip()), 0
                    cur.chain = "chain" in w[3:]
                    self.structs[w[1]] = cur
                elif w[0] == "shift":                          # "shift 8 @jp": all that follows is 8 bytes further on
                    shift += int(w[1], 16)
                    cur.size += int(w[1], 16)
                elif w[0] == "global":
                    self.globals[w[1]] = w[2]
                elif w[0] == "class":
                    for c in w[2:]:
                        a, _, b = c.partition("-")
                        for k in range(int(a), int(b or a) + 1):
                            self.classes[k] = w[1]
                elif w[0] == "placement":
                    for x in w[2:]:
                        self.placements[x] = w[1]
                elif w[0] == "func":
                    self.args[w[1]] = [None if x == "-" else x for x in w[2:]]
                elif w[0] == "alloc":
                    self.allocs[w[1]] += w[2:]
                elif w[0] == "cast":
                    self.casts.append(w[1:4])
                elif w[0] == "use":                            # "use Function r4:2c,2e=Type* ..."
                    for x in w[2:]:
                        reg, _, t = x.partition("=")
                        reg, _, offs = reg.partition(":")
                        self.uses[w[1]].append((reg, [o if o in "x+" else int(o, 16) for o in offs.split(",") if o], t))
                elif w[0] == "register":
                    self.registers[int(w[1], 16)] = w[2]
                elif w[0] == "returns":
                    self.returns[w[1]] = w[2]
                else:
                    m = re.match(r"(\w+)(?:\[(\w+)\])?$", w[2])
                    off = int(w[0], 16) + shift
                    if off in cur.fields or any(f.name == m.group(1) for f in cur.fields.values()):
                        raise SystemExit("%s:%d: offset or name used twice in %s" % (path, num, cur.name))
                    cur.fields[off] = Field(off, w[1], m.group(1), int(m.group(2) or "1", 0), 0, note.strip())
            except (IndexError, ValueError, AttributeError):
                raise SystemExit("%s:%d: cannot read: %s" % (path, num, line.strip()))
        for s in self.structs.values():
            for f in s.fields.values():
                f.size = self.sizeof(f.type) or 1 << 20            # a structure without a fixed size fills the rest

    def sizeof(self, t):
        if t.endswith("*") or t.startswith("offset<"):
            return 4
        return SIZES.get(t) or (self.structs[t].size if t in self.structs else 4)

    def find(self, sname, off):
        """(field, offset inside it) at an offset of a structure, or None"""
        s = self.structs.get(sname)
        if not s:
            return None
        f = s.fields.get(off)
        if f:
            return f, 0
        best = None
        for f in s.fields.values():
            if f.off <= off < f.off + f.size * f.count and (best is None or f.off > best.off):
                best = f
        return (best, off - best.off) if best else None

    def path(self, sname, off):
        """How the source writes an offset: Camera_x, Background_layers+Layer_map, Hut_kong+0x2; None if unnamed"""
        r = self.find(sname, off)
        size = self.structs[sname].size if sname in self.structs else 0
        if not r and size and not 0 <= off < size:                  # another element of an array
            n, rest = divmod(off, size)
            sub = self.path(sname, rest) if rest else ""
            return None if sub is None else sname + "_SIZE" + ("*%d" % n if n != 1 else "") + ("+" + sub if sub else "")
        if not r:
            return None
        f, d = r
        name = "%s_%s" % (sname, f.name)
        if f.type in self.structs:
            i, d = divmod(d, f.size)
            if i:
                name += "+0x%X" % (i * f.size)
            if d or i == 0 and off != f.off:
                sub = self.path(f.type, d)
                return name + "+" + sub if sub else None
            return name
        return name + "+0x%X" % d if d else name


# -------------------------------------------------------------------- types
# None = not known
# ("c", n)                          constant
# ("k", n, step, value)             n + a multiple of step, such as index * 0x9C + 4. If value is not None, the multiple is
#                                   step times the one unknown it stands for, so that i * 8 + i becomes i * 9
# ("p", struct, offset, variant, step)  pointer. step is not 0 while an index has been added that no array accounts for yet.
#                                   The variant of an Actor pointer is the structure its +0x98 points to
# ("n", site)                       new heap block
# ("i", variant)                    index of a known actor
# ("o", struct, container, n)       distance from the start of a container to a structure inside it, plus n
def is_ptr(t):
    return t is not None and t[0] == "p"


class Note:
    """what one instruction touches"""
    __slots__ = ("ptr", "inner", "width", "kind", "fn", "imm")

    def __init__(self, ptr, inner, width, kind, fn, imm):
        self.ptr, self.inner, self.width, self.kind, self.fn, self.imm = ptr, inner, width, kind, fn, imm


class Fields:
    def __init__(self, dis, decls=None):
        self.g = dis
        self.d = dis.d
        self.decls = decls or Decls(dis.ver)
        self.name_of = {}
        for off in dis.funcs:
            self.name_of[off] = dis.label_name(off)
        self.addr_of = {n: o for o, n in self.name_of.items()}
        self.auto_globals()
        self.args = defaultdict(dict)       # function -> {register: type}
        self.votes = defaultdict(set)       # function, register -> set of types passed
        self.rets = {}
        self.sites = {}                     # Alloc call -> structure
        self.site_size = {}
        self.dirty = set()
        self.note = {}                      # instruction -> (struct, offset, width or None, kind, function)
        self.seed()

    # ---- starting points
    def auto_globals(self):
        """RAM symbols: declared type, by address"""
        self.gtype = {}
        by_name = {n: a for a, n in self.g.data_syms.items()}
        for n, t in self.decls.globals.items():
            if n in by_name:
                self.gtype[by_name[n]] = t
        self.granges = []
        for a, t in list(self.gtype.items()) + list(self.decls.registers.items()):
            size = self.decls.sizeof(t.split("[")[0])
            m = re.search(r"\[(\w+)\]", t)
            self.granges.append((a, a + size * (int(m.group(1), 0) if m else 1), t.split("[")[0]))
        self.granges.sort()

    def parse(self, t):
        """declared type -> pointer type for something that points to it"""
        m = re.match(r"(\w+)(?:<(\w+)>)?$", t)
        return ("p", m.group(1), 0, m.group(2), 0) if m and m.group(1) in self.decls.structs else None

    def seed(self):
        from actors import callbacks
        self.fixed = defaultdict(dict)
        cb = callbacks(self.g.ver, self.d)
        n = len(cb) // 3
        table = [cb[i * 3:i * 3 + 3] for i in range(n)]
        # classes that share an init or update function share the layout of their data
        parent = list(range(n))

        def find(x):
            while parent[x] != x:
                x = parent[x]
            return x
        owner = {}
        for c, (i, u, x) in enumerate(table):
            for a in (i, u):
                if a and u16(self.d, a - ROM_BASE) != 0x4770:
                    if a in owner:
                        parent[find(c)] = find(owner[a])
                    owner[a] = c
        self.class_struct = {}
        names = {}
        for c in range(n):
            r = find(c)
            if c in self.decls.classes:
                names[r] = self.decls.classes[c]
        for c in range(n):
            r = find(c)
            if r not in names:
                a = table[c][0] or table[c][1]
                if not a:
                    continue
                names[r] = self.name_of.get(a - ROM_BASE, "Class%d" % c).rsplit("_", 1)[0] + "Data"
            self.class_struct[c] = names[r]
        for s in set(self.class_struct.values()):
            if s not in self.decls.structs:
                st = self.decls.structs[s] = Struct(s, 0)
                st.auto = True
        for c, fs in enumerate(table):
            for a in fs:
                if a and c in self.class_struct:
                    self.vote(a - ROM_BASE, "r0", ("p", "Actor", 0, self.class_struct[c], 0))
        # state functions are called as state(actor, data)
        kinds = defaultdict(set)
        for c, fs in enumerate(table):
            for a in fs:
                if a and c in self.class_struct and a - ROM_BASE in self.name_of:
                    kinds[self.name_of[a - ROM_BASE].split("_")[0]].add(self.class_struct[c])
        for off, name in self.name_of.items():
            who, _, what = name.partition("_")
            if what.startswith("State") and len(kinds[who]) == 1:
                s, = kinds[who]
                self.vote(off, "r0", ("p", "Actor", 0, s, 0))
                self.vote(off, "r1", ("p", s, 0, None, 0))
        for pat, ts in self.decls.args.items():
            for fn in fnmatch.filter(self.addr_of, pat) if "*" in pat else [pat] if pat in self.addr_of else []:
                for k, t in enumerate(ts):
                    if t:                                          # "r5=Actor*": a register other than the usual one
                        reg, _, t = t.rpartition("=")
                        self.fixed[self.addr_of[fn]][reg or "r%d" % k] = self.of_decl(t)
        for fn, t in self.decls.returns.items():
            if fn in self.addr_of:
                self.rets[self.addr_of[fn]] = self.of_decl(t)
        self.fixed_rets = set(self.rets)
        self.rets_by_arg = {}                                      # "GetResource(1)": result when r0 is 1
        for fn, t in self.decls.returns.items():
            m = re.match(r"(\w+)\((\d+)\)$", fn)
            if m:
                self.rets_by_arg[m.group(1), int(m.group(2))] = self.of_decl(t)

    cur_fn, uses = None, ()

    def of_decl(self, t):
        """a declared register type: "Actor*" or "Actor<Player>*" """
        if t == "Placement*":
            return ("p", self.placement_of(), 0, None, 0)
        if t.startswith("index<"):
            return ("i", t[6:-1])
        m = re.match(r"(\w+)\.(\w+)\*$", t)                       # "Frontend.timer*": at that field
        if m:
            f, = [f for f in self.decls.structs[m.group(1)].fields.values() if f.name == m.group(2)]
            return ("p", m.group(1), f.off, None, 0)
        m = re.match(r"(\w+)\+(\w+)\*$", t)                       # "HeapBlock+8*": 8 bytes into the structure
        if m:
            return ("p", m.group(1), int(m.group(2), 16), None, 0)
        return self.parse(t[:-1]) if t.endswith("*") else None

    def of_use(self, reg, off, width):
        """what a register that cannot be followed holds, by a "use" line. The field has to fit the access exactly."""
        for r, offs, t in self.uses:
            if r == reg and (not offs and off not in ("x", "+") or off in offs) and "|" not in t:
                off = 0 if off in ("x", "+") else off
                p = self.of_decl(t)
                f = self.inner(p, off) if p else None
                f = f and self.decls.find(*f)
                if f and f[1] % f[0].size == 0 and f[0].size in (width, 4 if f[0].note.startswith("local") else width):
                    return p
        return None

    def one_of(self, reg, key, width=None):
        """names for an access that reaches one field or another, or an array by a computed index: "use" lines with "A|B",
        and those for register offsets (x) and for sums (+)"""
        for r, offs, t in self.uses:
            if r == reg and (key in offs or not offs and key == 0):
                if t.startswith('"'):
                    return t.strip('"').replace("_", " ")
                ps = [self.of_decl(x) for x in t.split("|")]
                fs = [self.decls.find(*self.inner(p)) for p in ps]
                if width and any(not f or f[0].size != width for f in fs):
                    continue
                names = [self.decls.path(p[1], p[2]) for p in ps]
                if names and all(names):
                    return " or ".join(names)
        return None

    # ---- lattice
    def join(self, a, b):
        if a == b:
            return a
        if a is None or b is None:
            return None
        if a[0] in "cp" and b[0] in "cp" and ("c", 0) not in (a, b):    # a loop over an array at a fixed address
            pa, pb = self.as_ptr(a), self.as_ptr(b)
            if is_ptr(pa) and is_ptr(pb):
                a, b = pa, pb
                if a == b:
                    return a
        if a == ("c", 0) and b[0] in "pn":
            return b
        if b == ("c", 0) and a[0] in "pn":
            return a
        if a[0] == b[0] == "i":
            v = self.join(("p", a[1], 0, None, 0), ("p", b[1], 0, None, 0))
            return ("i", v[1]) if v else None
        if a[0] in "ck" and b[0] in "ck":
            return self.multiple(a[1], gcd(a[1] - b[1], self.step_of(a), self.step_of(b)), None)
        if a[0] == b[0] == "p" and a[1] == b[1]:
            var = a[3] if a[3] == b[3] else None
            if var is None and a[3] and b[3]:                      # actors whose data start with the same structure
                v = self.join(("p", a[3], 0, None, 0), ("p", b[3], 0, None, 0))
                var = v[1] if v else None
            return self.pointer(a[1], min(a[2], b[2]), var, gcd(a[2] - b[2], a[4], b[4]))
        if a[0] == b[0] == "p" and a[2] == b[2]:                   # different structures that start with the same one
            sa, sb = self.bases(a[1]), self.bases(b[1])
            for s in sa:
                if s in sb:
                    size = self.decls.structs[s].size
                    return ("p", s, a[2], None, 0) if a[4] == b[4] == 0 and (not size or a[2] < size) else None
        if a[0] == b[0] == "p" and a[4] == b[4] == 0:              # a structure and the same one inside another
            sa, sb = self.nest(a), self.nest(b)
            for x in sa:
                if x in sb:
                    return ("p", x[0], x[1], None, 0)
        return None

    @staticmethod
    def signed(v):
        return v if v < 0x80000000 else v - (1 << 32)

    @staticmethod
    def unknown(st, reg, off):
        """state of a register; one that is not known gets a name, so that later uses of the same value can be matched"""
        t = st.get(reg)
        if t is None and reg != "sp":
            t = st[reg] = ("k", 0, 1, (off, reg))
        return t

    @staticmethod
    def step_of(t):
        return t[2] if t[0] == "k" else 0

    @staticmethod
    def multiple(c, step, value):
        """("k", ...) in its shortest form; None when nothing is known"""
        if step == 0:
            return ("c", c & 0xFFFFFFFF)
        if value is not None:
            return ("k", c, step, value)
        return None if step == 1 else ("k", c % step, step, None)

    def pointer(self, s, off, var, step):
        """steps over whole structures are dropped: every element looks the same"""
        size = self.decls.structs[s].size
        if step and self.decls.structs[s].chain:
            return ("p", s, off, var, 0)
        if step and size and step % size == 0:
            return ("p", s, off % size, var, 0)
        return ("p", s, off, var, step)

    def inner(self, t, extra=0):
        """(structure, offset) of the innermost structure an access falls in, or None if a step remains"""
        s, off, step = t[1], t[2] + extra, t[4]
        while True:
            r = self.decls.find(s, off)
            if step and not (r and r[0].count > 1 and step % r[0].size == 0):
                return None
            if not r and 0 < self.decls.structs[s].size <= off < 2 * self.decls.structs[s].size:     # the next element
                off -= self.decls.structs[s].size
                continue
            if not r or r[0].type not in self.decls.structs:
                return s, off
            s, off, step = r[0].type, r[1] % r[0].size, 0

    def nest(self, t):
        """(structure, offset) of every structure that contains the place t points to, from the outside in"""
        out, s, off = [], t[1], t[2]
        while True:
            out.append((s, off))
            r = self.decls.find(s, off)
            if not r or r[0].type not in self.decls.structs:
                return out
            s, off = r[0].type, r[1] % r[0].size

    def starts(self, t, s):
        """does pointer t point to the start of a structure s?"""
        if t[4]:
            return False
        return any(off == 0 and s in self.bases(name) for name, off in self.nest(t))

    def bases(self, s):
        out = []
        while s in self.decls.structs:
            out.append(s)
            f = self.decls.structs[s].fields.get(0)
            s = f.type if f and f.count == 1 else None
        return out

    def vote(self, fn, reg, t):
        if t is None or t[0] not in "pi":
            return
        v = self.votes[(fn, reg)]
        if t in v:
            return
        v.add(t)
        cur = None
        for x in v:
            cur = x if cur is None else self.join(cur, x)
            if cur is None:
                break
        old = self.args[fn].get(reg)
        if cur != old:
            self.args[fn][reg] = cur
            self.dirty.add(fn)

    # ---- memory
    def placement_of(self, data=None):
        """layout of the placement entries the current function reads: by its name, or by the class data of the actor"""
        name = self.name_of.get(self.cur_fn, "")
        for pat, s in self.decls.placements.items():
            if fnmatch.fnmatchcase(name, pat):
                return s
        return self.decls.placements.get(data, "Placement")

    def field_type(self, t, extra=0):
        """type of what is loaded from pointer t (+extra)"""
        r = self.inner(t, extra)
        if not r:
            return None
        s, off = r
        f = self.decls.find(s, off)
        for fn, field, to in self.casts:                           # "cast Function Struct_field Type*"
            if f and not f[1] and field == s + "_" + f[0].name:
                return self.of_decl(to)
        if s == "Actor":
            if off == 0x98:
                return ("p", t[3], 0, None, 0) if t[3] else None
        if not f or f[1] % f[0].size:
            return None
        if f[0].type == "Placement*":
            return ("p", self.placement_of(t[3]), 0, None, 0)
        t = f[0].type
        if t.startswith("offset<"):
            return ("o", t[7:-1], s, 0)
        return self.of_decl(t) if t.endswith("*") or t.startswith("index") else None

    def global_at(self, a):
        """constant address -> pointer type"""
        for lo, hi, t in self.granges:
            if lo <= a < hi:
                return lo, t
        return None

    def as_ptr(self, t):
        """a constant that is the address of a declared structure becomes a pointer"""
        if t and t[0] == "c":
            r = self.global_at(t[1])
            if r and not r[1].endswith("*") and not r[1].startswith("index"):
                p = self.parse(r[1])
                if p:
                    size = self.decls.structs[p[1]].size or 1 << 30
                    return ("p", p[1], (t[1] - r[0]) % size, p[3], 0)
        return t

    def load(self, base, extra, width):
        if base is None:
            return None
        if base[0] == "c":
            a = (base[1] + (extra or 0)) & 0xFFFFFFFF
            r = self.global_at(a)
            if r and (r[1].endswith("*") or r[1].startswith("index")) and (a - r[0]) % 4 == 0:
                return self.of_decl(r[1])
            base = self.as_ptr(("c", a))
            extra = 0
        elif base[0] == "k" and base[2] % 4 == 0:                  # an entry of a table of pointers
            r = self.global_at((base[1] + (extra or 0)) & 0xFFFFFFFF)
            return self.of_decl(r[1]) if r and r[1].endswith("*") else None
        return self.field_type(base, extra or 0) if is_ptr(base) else None

    def target_struct(self, base, extra):
        """what a pointer stored at base+extra points to (declared), or None"""
        if base is None:
            return None
        if base[0] == "c":
            r = self.global_at(base[1] + extra)
            if r and r[1].endswith("*") and (base[1] + extra - r[0]) % 4 == 0:
                return self.of_decl(r[1])
            base = self.as_ptr(("c", base[1] + extra))
            extra = 0
        if is_ptr(base):
            return self.field_type(base, extra)
        return None

    def add(self, a, b, sign=1):
        a, b = self.as_ptr(a), self.as_ptr(b)
        if not is_ptr(a) and is_ptr(b) and sign > 0:
            a, b = b, a
        if is_ptr(a):
            if b is None or b[0] == "k" and b[2] == 1 and self.arm:
                return a if self.arm else ("p", a[1], a[2], a[3], 1)     # the sound driver only steps by whole channels
            if b[0] == "i":
                return ("p", "Actor", 0, b[1], 0) if a[1] == "Actor" and a[2] == 0 else None
            if b[0] == "o":
                return ("p", b[1], b[3], None, 0) if sign > 0 and self.starts(a, b[2]) else None
            if b[0] not in "ck":
                return None
            v = self.signed(b[1])
            return self.pointer(a[1], a[2] + sign * v, a[3], gcd(a[4], self.step_of(b))) if abs(v) < 0x1000 else None
        if a is None or b is None:
            return None
        if b[0] == "o" and sign > 0:
            a, b = b, a
        if a[0] == "o":
            return ("o", a[1], a[2], a[3] + sign * self.signed(b[1])) if b[0] == "c" else None
        if a[0] == "n":
            return a if b == ("c", 0) else None
        if a[0] in "ck" and b[0] in "ck":
            sa, sb = self.step_of(a), self.step_of(b)
            va, vb = a[3] if sa else None, b[3] if sb else None
            c = a[1] + sign * b[1]
            if va == vb and va is not None:
                return self.multiple(c, abs(sa + sign * sb), va)
            if not sb:
                return self.multiple(c, sa, va)
            if not sa and sign > 0:
                return self.multiple(c, sb, vb)
            return self.multiple(c, gcd(sa, sb), None)
        return a if a[0] == "i" and (a == b or b == ("c", 0)) else None

    # ---- one function
    def ops(self, off):
        """decoded form of an instruction, cached"""
        r = self.cache.get(off)
        if r is not None:
            return r
        size, mode, mn, ops = self.g.insn[off]
        m = re.match(r"(ldr|ldrb|ldrh|ldrsb|ldrsh|str|strb|strh) (\w+), \[(\w+)(?:, (#?)(-?\w+))?\]$", mn + " " + ops)
        if m:
            w = 1 if mn.endswith("b") else 2 if mn.endswith("h") else 4
            if m.group(3) == "pc":
                lit = ((off + 4) & ~3) + int(m.group(5), 0)
                r = ("lit", m.group(2), u32(self.d, lit))
            else:
                r = ("ld" if mn[0] == "l" else "st", m.group(2), m.group(3),
                     int(m.group(5), 0) if m.group(4) else 0, None if m.group(4) or not m.group(5) else m.group(5), w)
        elif mn == "bl":
            r = ("bl", self.g.target(ops))
        elif mn in ("adds", "add", "subs", "sub"):
            p = [x.strip() for x in ops.split(",")]
            if len(p) == 2:
                p = [p[0], p[0], p[1]]
            r = ("add", p[0], p[1], int(p[2][1:], 0) if p[2][0] == "#" else p[2], 1 if mn[0] == "a" else -1)
        elif mn in ("movs", "mov"):
            a, b = [x.strip() for x in ops.split(",")]
            r = ("mov", a, int(b[1:], 0) if b[0] == "#" else b)
        elif mn in ("lsls", "lsrs", "asrs"):
            p = [x.strip() for x in ops.split(",")]
            r = ("shift", mn, p[0], p[1], int(p[2][1:], 0)) if len(p) == 3 and p[2][0] == "#" else ("kill", (p[0],))
        elif mn in ("rsbs", "mvns"):
            p = [x.strip() for x in ops.split(",")]
            r = ("neg", p[0], p[1], mn)
        elif mn in ("cmp", "cmn", "tst", "push") or mn[0] == "b":
            r = ("nop",)
        elif mn == "pop":
            r = ("kill", tuple(re.findall(r"r\d+", ops)))
        elif mn in ("ldm", "stm"):
            regs = re.findall(r"r\d+", ops)
            r = ("block", mn, regs[0], regs[1:])
        elif mn == "muls":
            p = [x.strip() for x in ops.split(",")]
            r = ("mul", p[0], p[1], p[2] if len(p) > 2 else p[0])
        else:
            r = ("kill", tuple(re.findall(r"^\w+", ops)))
        self.cache[off] = r
        return r

    def arm_ops(self, off):
        """an ARM instruction as a list of the forms of ops(), and whether it is conditional; cached"""
        r = self.cache.get(off)
        if r is not None:
            return r
        size, mode, mn, ops = self.g.insn[off]
        m = re.match(r"(ldrs[bh]|ldr[bh]?|str[bh]?|bl|b|bx|adds?|subs?|rsbs?|mvns?|movs?|mla|mul|lsls?|lsrs?|asrs?|orrs?|ands?|bics?|"
                     r"ldm|stm|push|pop|stmdb|cmp|cmn|tst)(%s)?$" % "|".join(CONDS), mn)
        base, cond = m.groups() if m else (mn, None)
        p = [x.strip() for x in re.split(r",(?![^\[{]*[\]}])", ops)]
        num = lambda x: int(x[1:], 0)
        out = []
        if base[:3] in ("ldr", "str"):
            w = 1 if base[-1] == "b" else 2 if base[-1] == "h" else 4
            kind = "ld" if base[0] == "l" else "st"
            a = [x.strip() for x in p[1].strip("[]!").split(",")]
            if a[0] == "pc":
                out = [("lit", p[0], u32(self.d, off + 8 + num(a[1])))]
            else:
                imm, rx = 0, None
                if len(a) > 1 and a[1][0] == "#":
                    imm = num(a[1])
                elif len(a) > 1:
                    rx = a[1].lstrip("-")
                    if len(a) > 2:                                 # [rb, rx, lsl #n]
                        out.append(("shift", "lsls", "index", rx, num(a[2].split()[1])))
                        rx = "index"
                out.append((kind, p[0], a[0], imm, rx, w))
                if len(p) > 2:                                     # [rb], #n
                    out.append(("add", a[0], a[0], num(p[2]), 1))
        elif base == "bl":
            out = [("bl", self.g.target(ops))]
        elif base in ("add", "adds", "sub", "subs") and len(p) in (3, 4):
            b = num(p[2]) if p[2][0] == "#" else p[2]
            if len(p) == 4 and p[3].startswith("lsl #"):
                out.append(("shift", "lsls", "index", b, num(p[3].split()[1])))
                b = "index"
            out.append(("add", p[0], p[1], b, 1 if base[0] == "a" else -1) if len(p) == 3 or b == "index" else ("kill", (p[0],)))
        elif base in ("mov", "movs") and len(p) == 2:
            out = [("mov", p[0], num(p[1]) if p[1][0] == "#" else p[1])]
        elif base in ("lsl", "lsls", "lsr", "lsrs") and p[2][0] == "#":
            out = [("shift", base[:3] + "s", p[0], p[1], num(p[2]))]
        elif base == "mul":
            out = [("mul", p[0], p[1], p[2])]
        elif base == "mla":
            out = [("mul", "index", p[1], p[2]), ("add", p[0], p[3], "index", 1)]
        elif base in ("push", "stmdb"):
            out = [("save", tuple(x.strip() for x in re.search(r"\{(.*)\}", ops).group(1).split(",")))]
        elif base in ("cmp", "cmn", "tst", "b", "bx", "msr"):
            pass
        elif base in ("ldm", "stm", "pop"):
            regs = [x.strip() for x in re.search(r"\{(.*)\}", ops).group(1).split(",")]
            if base == "ldm" and not p[0].startswith("sp"):
                out = [("ld", x, p[0], 4 * i, None, 4) for i, x in enumerate(regs)]
            elif base != "stm":
                out = [("restore", tuple(regs))]
        elif base in ("umull", "smull", "umlal"):
            out = [("kill", (p[0], p[1]))]
        else:
            out = [("kill", (p[0],))]
        r = self.cache[off] = (out, bool(cond))
        return r

    def written(self, fn):
        """registers an ARM function changes, with those of the functions it calls; without those it saves and restores"""
        if fn not in self.clobbers:
            self.clobbers[fn] = out = {"lr"}
            seen, work, saved, back = set(), [fn], set(), set()
            while work:
                off = work.pop()
                if off in seen or off not in self.g.insn:
                    continue
                seen.add(off)
                for op in self.arm_ops(off)[0]:
                    if op[0] in ("save", "st") and op[2:3] in ((), ("sp",)):
                        saved.add(op[1:4])
                    elif op[0] in ("restore", "ld") and op[2:3] in ((), ("sp",)):
                        back.add(op[1:4])
                    if op[0] == "bl":
                        out |= self.written(op[1])
                    elif op[0] == "kill":
                        out |= set(op[1])
                    elif op[0] not in ("st", "save", "restore"):
                        out.add(op[1] if op[0] != "shift" else op[2])
                if off not in self.arm_jumps:                      # a jump back into the caller's loop does not return
                    work += [n for n in self.succ(off) if n == fn or n not in self.g.funcs]
            for op in saved & back:
                out -= set(op[0]) if isinstance(op[0], tuple) else {op[0]}
        return self.clobbers[fn]

    def step(self, off, st, fn, final):
        if self.g.insn[off][1] == "t":
            return self.execute(off, self.ops(off), st, fn, final)
        ops, cond = self.arm_ops(off)
        old = dict(st) if cond else None
        for op in ops:
            if op[0] == "bl" and op[1] is not None:                # hand-written: any register can be an argument or survive
                for r, v in list(st.items()):
                    v = self.as_ptr(v)
                    if is_ptr(v) and r != "index" and r not in self.fixed[op[1]]:
                        self.vote(op[1], r, v)
                for r in self.written(op[1]):
                    st[r] = None
            elif op[0] == "save":
                st.update({("push", r): st.get(r) for r in op[1]})
            elif op[0] == "restore":
                st.update({r: st.get(("push", r)) for r in op[1]})
            else:
                self.execute(off, op, st, fn, final)
        if cond:
            for r in set(st) | set(old):
                st[r] = self.join(old.get(r), st.get(r))

    def execute(self, off, op, st, fn, final):
        k = op[0]
        if k == "lit":
            st[op[1]] = ("c", op[2])
        elif k == "ld" or k == "st":
            _, rd, rb, imm, rx, w = op
            if rb == "sp":
                if k == "ld":
                    st[rd] = st.get(("s", imm))
                elif not rx:
                    st[("s", imm)] = st.get(rd)
                return
            base, extra = st.get(rb), imm
            if rx:
                x = self.unknown(st, rx, off)
                base = self.add(base, x)
            else:
                base = self.as_ptr(base) if base and base[0] == "c" and not imm else base
            if final and base is None and imm and not rx:
                base = self.of_use(rb, imm, w)
            if final and base is not None:
                b = self.as_ptr(("c", (base[1] + extra) & 0xFFFFFFFF)) if base[0] == "c" else base
                if imm and not rx and (not is_ptr(b) or not self.inner(b, 0 if base[0] == "c" else extra) or
                                          not self.decls.path(b[1], b[2] + (0 if base[0] == "c" else extra))):
                    u = self.of_use(rb, imm, w)
                    base, b = (u, u) if u else (base, b)
                if is_ptr(b):
                    e = 0 if base[0] == "c" else extra
                    self.record(off, b, e, w, k, fn, None if rx or base[0] == "c" else imm)
                    if not self.name(off):
                        self.either[off] = self.one_of(rb, "x" if rx else imm, w)
            if k == "ld":
                st[rd] = self.load(base, extra, w)
            elif w == 4:
                v = st.get(rd)
                if v and v[0] == "n":
                    t = self.target_struct(base, extra)
                    if t and self.sites.get(v[1]) != t:
                        self.sites[v[1]] = t
                        self.dirty.add(fn)
                elif v and v[0] == "c" and v[1] & 1 and is_ptr(base) and base[1] == "Actor" and base[2] + extra == 0x48:
                    t = (v[1] & ~1) - ROM_BASE
                    if t in self.g.funcs and base[3]:
                        self.vote(t, "r0", ("p", "Actor", 0, base[3], 0))
                        self.vote(t, "r1", ("p", base[3], 0, None, 0))
        elif k == "add":
            _, rd, ra, b, sign = op
            if ra == "sp" or rd == "sp":
                if rd != "sp":
                    st[rd] = None
                return
            a = self.unknown(st, ra, off)
            bt = ("c", b) if isinstance(b, int) else self.unknown(st, b, off)
            t = self.add(a, bt, sign)
            if final and is_ptr(t):
                pa, pb = self.as_ptr(a), self.as_ptr(bt)
                p, c = (pa, bt) if is_ptr(pa) else (pb, a)
                if is_ptr(p) and c and c[0] in "ck" and c[1]:
                    self.record(off, p, sign * self.signed(c[1]), None, "addr", fn, b if isinstance(b, int) and sign > 0 else None,
                                self.step_of(c))
                    if not self.name(off):
                        self.either[off] = self.one_of(rd, "+")
            st[rd] = t
        elif k == "mov":
            _, rd, b = op
            st[rd] = ("c", b) if isinstance(b, int) else self.unknown(st, b, off)
        elif k == "shift":
            _, mn, rd, rs, n = op
            v = self.unknown(st, rs, off)
            if v and v[0] == "c":
                x = v[1]
                if mn == "lsls":
                    x = x << n & 0xFFFFFFFF
                elif mn == "lsrs":
                    x >>= n
                else:
                    x = (x - (1 << 32) if x >> 31 else x) >> n & 0xFFFFFFFF
                st[rd] = ("c", x)
            else:
                if mn == "lsls" and v and v[0] == "k":
                    st[rd] = self.multiple(v[1] << n, v[2] << n, v[3])
                else:
                    st[rd] = v if v and v[0] == "i" else None
        elif k == "mul":
            a, b = self.unknown(st, op[2], off), self.unknown(st, op[3], off)
            if b and b[0] == "c":
                a, b = b, a
            if a and a[0] == "c" and b and b[0] in "ck":
                st[op[1]] = self.multiple(a[1] * b[1], a[1] * self.step_of(b), b[3] if b[0] == "k" else None)
            else:
                st[op[1]] = b if b and b[0] == "i" else None
        elif k == "neg":
            v = st.get(op[2])
            st[op[1]] = ("c", (-v[1] if op[3] == "rsbs" else ~v[1]) & 0xFFFFFFFF) if v and v[0] == "c" else None
        elif k == "kill":
            for r in op[1]:
                st[r] = None
        elif k == "block":
            _, mn, rb, regs = op
            base = st.get(rb)
            for i, r in enumerate(regs):
                if mn == "ldm":
                    st[r] = self.load(base, 4 * i, 4)
            st[rb] = self.add(base, ("c", 4 * len(regs)))
        elif k == "bl" and op[1] not in self.g.local_syms:       # a BL to a local label is only a far jump
            t = op[1]
            name = self.name_of.get(t, "")
            if name.startswith("CallVia"):
                f = st.get("r" + name[-1]) if name[-1].isdigit() else None
                t = (f[1] & ~1) - ROM_BASE if f and f[0] == "c" else None
            if t is not None:
                for r in ("r0", "r1", "r2", "r3"):
                    v = self.as_ptr(st.get(r))
                    if v is not None and v[0] in "pi" and r not in self.fixed[t]:
                        self.vote(t, r, v)
                self.callers[t].add(fn)
            res = None
            if name == "Alloc":
                sz = st.get("r0")
                if sz and sz[0] == "c":
                    self.site_size[off] = sz[1]
                res = self.sites.get(off) or self.alloc_type(fn, sz) or ("n", off)
            elif t is not None:
                r0 = st.get("r0")
                res = self.rets_by_arg.get((name, r0[1])) if r0 and r0[0] == "c" else None
                res = res or self.rets.get(t)
                if name == "Actor_Spawn":                          # (class, x, y) returns the index of the new actor
                    res = ("i", self.class_struct.get(r0[1]) if r0 and r0[0] == "c" else None)
            for r in ("r1", "r2", "r3", "ip", "lr"):
                st[r] = None
            st["r0"] = res

    def alloc_type(self, fn, size):
        """structure of a block allocated by a function with an "alloc" line; the size tells several apart"""
        ts = self.decls.allocs.get(self.name_of.get(fn), [])
        if len(ts) > 1:
            ts = [t for t in ts if size and size[0] == "c" and self.decls.structs[t].size == size[1]]
        return self.parse(ts[0]) if ts else None

    def record(self, off, p, extra, w, kind, fn, imm, step=0):
        """imm: the immediate of the instruction if it is the whole offset from the start of the structure"""
        t = self.pointer(p[1], p[2] + extra, p[3], gcd(p[4], step))
        self.note[off] = Note(t, self.inner(t), w, kind, fn, imm if p[2] == 0 else None)

    def succ(self, off):
        size, mode, mn, ops = self.g.insn[off]
        if mode == "a" and ops.startswith("pc,") and off in self.arm_jumps:
            return self.arm_jumps[off]
        if mode == "a" and (mn in ("pop", "ldm", "ldr", "mov") and re.search(r"\bpc\b", ops.split(",")[0] if mn in ("ldr", "mov") else ops)):
            return []
        if mn == "b" or (mn[0] == "b" and mn[1:] in CONDS):
            t = self.g.target(ops)
            return ([t] if t is not None else []) + ([off + size] if mn != "b" else [])
        if mn == "bl" and self.g.target(ops) in self.g.local_syms:
            return [self.g.target(ops)]
        if mn == "bx" or (mn == "pop" and "pc" in ops):
            return []
        if (mn in ("mov", "add")) and ops.startswith("pc"):
            return self.tables.get(off, [])
        return [off + size]

    def enter(self, fn):
        self.cur_fn, self.arm = fn, self.g.insn[fn][1] == "a"
        name = self.name_of.get(fn, "")
        self.uses = [u for pat, us in self.decls.uses.items() if fnmatch.fnmatchcase(name, pat) for u in us]

    def rest_of(self, fn, end):
        """code the walk does not reach, such as what an interrupt handler returns to: only "use" lines count there"""
        self.enter(fn)
        off, st = fn, {}
        while self.uses and off < end:
            if off not in self.g.insn:
                off += 2
                continue
            if off not in self.seen:
                self.step(off, st, fn, True)
            off += self.g.insn[off][0]

    def run_function(self, fn, final=False):
        """block-level fixed point; registers that differ between paths lose their type"""
        self.enter(fn)
        self.casts = [c for c in self.decls.casts if fnmatch.fnmatchcase(self.name_of.get(fn, ""), c[0])]
        entry = {r: t for r, t in self.args[fn].items() if t}
        entry.update({r: t for r, t in self.fixed[fn].items() if t})
        states = {fn: entry}
        work = [fn]
        rounds = Counter()
        ret = "none"
        insn, leaders = self.g.insn, self.leaders
        while work:
            b = work.pop()
            st = dict(states[b])
            off = b
            while True:
                if off not in insn or (insn[off][1] == "a") != self.arm:
                    nxt = []
                    break
                self.step(off, st, fn, False)
                nxt = self.succ(off)
                if len(nxt) == 1 and nxt[0] == off + insn[off][0] and nxt[0] not in leaders:
                    off = nxt[0]
                    continue
                break
            for n in nxt:
                if n in self.g.funcs and n != fn:
                    continue
                old = states.get(n)
                if old is None:
                    states[n] = {k: v for k, v in st.items() if v is not None}
                    work.append(n)
                else:
                    new = {}
                    for k, v in old.items():
                        j = self.join(v, st.get(k))
                        if j is not None:
                            new[k] = j
                    if new != old:
                        rounds[n] += 1
                        if rounds[n] > 6:                          # keeps moving: give up what changes
                            new = {k: v for k, v in new.items() if old.get(k) == v}
                        states[n] = new
                        work.append(n)
        # second walk with settled states: results, notes
        ret = []
        for b, s in states.items():
            st = dict(s)
            off = b
            while off in insn and (insn[off][1] == "a") == self.arm:
                if insn[off][2] == "bx":                       # "pop {r0}; bx r0" returns nothing, "pop {r1}; bx r1" returns r0
                    ret.append(st.get("r0"))
                    break
                self.step(off, st, fn, final)
                self.seen.add(off)
                nxt = self.succ(off)
                if len(nxt) == 1 and nxt[0] == off + insn[off][0] and nxt[0] not in leaders:
                    off = nxt[0]
                    continue
                break
        if fn not in self.fixed_rets and ret:
            r = ret[0]
            for x in ret[1:]:
                r = self.join(r, x)
            r = self.as_ptr(r)
            r = r if r and r[0] in "pn" else None
            if r and r[0] == "n":
                r = self.sites.get(r[1])
            if r != self.rets.get(fn):
                self.rets[fn] = r
                self.dirty |= self.callers[fn]

    def analyse(self):
        g = self.g
        self.cache, self.leaders, self.tables, self.clobbers = {}, set(), {}, {}
        self.arm_jumps = g.arm_jumps
        for targets in g.arm_jumps.values():
            self.leaders.update(targets)
        self.callers = defaultdict(set)
        for off, (size, mode, mn, ops) in g.insn.items():
            if mn[0] == "b" and (mn == "b" or mn[1:] in CONDS or
                                 mn == "bl" and mode == "t" and g.target(ops) in g.local_syms):
                t = g.target(ops)
                if t is not None:
                    self.leaders.add(t)
                    self.leaders.add(off + size)
        for off, words in g.jump_tables.items():
            self.tables[off] = words
            self.leaders.update(words)
        code = [f for f in g.funcs if f in g.insn]
        self.dirty, self.seen, self.either = set(code), set(), {}
        self.runs = 0
        for rnd in range(14):
            todo, self.dirty = self.dirty, set()
            if not todo:
                break
            for fn in sorted(todo):
                if fn in g.insn:
                    self.run_function(fn)
                    self.runs += 1
        self.dirty, self.seen = set(), set()
        self.note = {}
        for fn in code:
            self.run_function(fn, True)
        for fn, end in zip(code := sorted(code), code[1:] + [code[-1]]):
            self.rest_of(fn, end)
        # sizes of blocks whose structure was not declared
        for site, t in self.sites.items():
            s = self.decls.structs.get(t[1])
            if s and s.auto and site in self.site_size:
                s.size = max(s.size, self.site_size[site])
        return self


    # ---- names
    def name(self, off):
        """name of the field an instruction touches, written from the start of the structure"""
        n = self.note.get(off)
        return self.either.get(off) or (self.decls.path(n.ptr[1], n.ptr[2]) if n and n.inner else None)

    def is_partial_sum(self, off):
        """adds r0, #0xFF ; adds r0, #0x21: only the sum is a field"""
        if self.g.insn[off][1] == "a":
            return False
        a, nxt = self.ops(off), off + self.g.insn[off][0]
        b = self.ops(nxt) if nxt in self.g.insn and self.g.insn[nxt][1] == "t" else None
        return a[0] == "add" and b is not None and b[0] == "add" and b[1] == b[2] == a[1] and isinstance(b[3], int)

    def shown(self, off):
        """for gen_asm: (text for the immediate or None, comment or None)"""
        n, name = self.note.get(off), self.name(off)
        if not name or n.kind == "addr" and self.is_partial_sum(off):
            return None, None
        return (name, None) if not self.either.get(off) and n.imm is not None and n.imm == n.ptr[2] else (None, name)

    def data_path(self, v):
        """gCamera+Camera_y for an address inside a global structure"""
        for a, end, s in self.granges:
            if a < v < end and s in self.decls.structs and a in self.g.data_syms:
                n, off = divmod(v - a, self.decls.sizeof(s))
                p = self.decls.path(s, off) if off else ""
                if p is not None:
                    return self.g.data_syms[a] + ("+%d*%s_SIZE" % (n, s) if n else "") + ("+" + p if p else "")
        return None

    def total(self):
        """(uses that have a field name, all uses of structures)"""
        ns = [off for off, n in self.note.items() if not (n.kind == "addr" and self.is_partial_sum(off))]
        return sum(1 for off in ns if self.name(off)), len(ns)

    def equates(self):
        """.set lines for the assembler"""
        out = []
        for name, s in sorted(self.decls.structs.items()):
            if s.size:
                out.append("\t.set %s_SIZE, 0x%X" % (name, s.size))
            out += ["\t.set %s_%s, 0x%X" % (name, f.name, o) for o, f in sorted(s.fields.items())]
        return out


def analysed(ver):
    import gen_asm
    gen_asm.CODE_LIMIT = gen_asm.CODE_END[ver]
    g = gen_asm.Disasm(ver)
    g.run()
    return Fields(g).analyse()


def main():
    F = analysed(sys.argv[1])
    use = defaultdict(lambda: defaultdict(lambda: [set(), set(), set()]))      # struct -> offset -> widths, readers, writers
    good, bad, lost = Counter(), Counter(), 0
    for off, n in F.note.items():
        if n.kind == "addr" and F.is_partial_sum(off):
            continue
        if n.inner:
            (s, o), txt = n.inner, "%X" % n.inner[1]
            (good if F.decls.path(s, o) else bad)[s] += 1
        else:
            s, o, txt = n.ptr[1], n.ptr[2], None
            lost += 1
        u = use[s][(o, 0 if n.inner else n.ptr[4])]
        u[0].add({1: "8", 2: "16", 4: "32", None: "&"}[n.width])
        u[2 if n.kind == "st" else 1].add(F.name_of.get(n.fn, "?"))
    if len(sys.argv) == 2:
        print("%-28s %6s %9s %9s %8s" % ("structure", "size", "named", "unnamed", "offsets"))
        for s in sorted(F.decls.structs, key=lambda s: (-bad[s], -good[s], s)):
            o = [o for o, step in use[s] if not step]
            print("%-28s 0x%-4X %9d %9d  %d/%d named" % (s, F.decls.structs[s].size, good[s], bad[s],
                                                         sum(1 for x in o if F.decls.path(s, x)), len(o)))
        g, b = sum(good.values()), sum(bad.values())
        print("total: %d of %d uses named, %d more go through an index that no declared array explains" % (g, g + b, lost))
        return
    for s in sys.argv[2:]:
        print("== %s size 0x%X %s" % (s, F.decls.structs[s].size, F.decls.structs[s].note))
        for o, step in sorted(use[s]):
            w, rd, wr = use[s][(o, step)]
            print("%4X%-7s %-6s %-24s W: %s | R: %s" % (o, "+%Xn" % step if step else "", "/".join(sorted(w)),
                                                        (F.decls.path(s, o) or "-").replace(s + "_", "", 1),
                                                        " ".join(sorted(wr)), " ".join(sorted(rd))))


if __name__ == "__main__":
    main()
