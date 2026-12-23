#!/usr/bin/env python3
"""Both text banks in every language, as readable .txt and as JSON.

Bank (archive type 8): u32 offset[count + 1], the last one is the bank size. String: u32 flags, then characters.
  US, EU         one byte per character, Windows-1252, 0 ends the string
  JP, flag 0x20  16-bit characters: 0xFFFF new line, 0xFFFE new page, 0xFFFD end. Below 0x80 the code is a cell of the
                 8x8 font (rows of 16, 13 in use, starting at the space). 0x80 and up are kana; high byte 0x0E adds a
                 dakuten and 0x0F a handakuten.
The font has one shape for hiragana and katakana he and ri, and '-' doubles as the long vowel mark. These are told apart
by the characters around them, so a few may be wrong; "codes" in the JSON keeps the original values.
Ids are the ones the code passes to Text_Get: the second bank starts at 10000.
"""
import os
import unicodedata

from common import u16, u32
from gfx import Assets, write_json

EU_LANG = ["en", "fr", "de", "it", "es"]
KANA = ("あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわをんアイウエオカキクケコサシスセソタチツテトナニヌネノハヒフホマミムメモ"
        "ヤユヨラルレロワンヲぁぃぅぇぉゃゅょっァィゥェォャュョッ・…～？！。、「」゛゜")
ASCII_CELLS = 13


def jp_char(c):
    lo, hi = c & 0xFF, c >> 8
    if c == 0xFFFF:
        return "\n"
    if c == 0xFFFE:
        return "\f"
    if hi in (0, 0x0E, 0x0F) and 0 <= lo - 0x80 < len(KANA):
        return unicodedata.normalize("NFC", KANA[lo - 0x80] + {0: "", 0x0E: "\u3099", 0x0F: "\u309A"}[hi])
    if hi == 0 and lo & 15 < ASCII_CELLS:
        return chr(0x20 + (lo >> 4) * ASCII_CELLS + (lo & 15))
    return "\\u%04X" % c


def is_kata(c):
    return "ァ" <= c <= "ヺ" or c == "ー"


def is_hira(c):
    return "ぁ" <= c <= "ゖ"


def fix_shared(s):
    s = list(s)
    for i, c in enumerate(s):
        prev, nxt = s[i - 1] if i else " ", s[i + 1] if i + 1 < len(s) else " "
        if c == "-" and (is_kata(prev) or is_hira(prev)):
            s[i] = "ー"
        elif c in "へべぺり":
            word = is_kata(nxt) or nxt in "-～"             # katakana follows
            if c == "へ" and not word:
                kata = False                                 # the particle, or a hiragana word
            elif c == "へ" and is_hira(prev):
                kata = nxt == "ン" or "".join(s[i + 1:i + 4]) == "トへト"
            else:
                kata = is_kata(prev) or prev == "～" or word and (c in "べぺ" or not is_hira(prev))
            if kata:
                s[i] = chr(ord(c) + 0x60)
    return "".join(s)


def strings(bank):
    """[(flags, text, 16-bit codes or None)]"""
    out = []
    for i in range(u32(bank, 0) // 4 - 1):
        p = u32(bank, 4 * i)
        flags, p, codes = u32(bank, p), p + 4, None
        if flags & 0x20:
            codes = []
            while u16(bank, p) != 0xFFFD:
                codes.append(u16(bank, p))
                p += 2
            s = fix_shared("".join(map(jp_char, codes)))
        else:
            s = bank[p:bank.index(b"\0", p)].decode("cp1252", "backslashreplace")
        out.append((flags, s.replace("\x0c", "\f"), codes))
    return out


def extract(ver, out, log=print):
    a, index = Assets(ver), []
    langs = a.count(8) // 2
    for k in range(2 * langs):
        lang = EU_LANG[k % langs] if ver == "eu" else {"us": "en", "jp": "ja"}[ver]
        first = 10000 * (k // langs)
        rows = [{"id": first + i, "flags": "0x%02X" % f, "text": s, **({"codes": " ".join("%04X" % c for c in cs)} if cs is not None else {})}
                for i, (f, s, cs) in enumerate(strings(a.stored(8, k)))]
        name = "%s_%s" % (lang, "extra" if first else "main")
        write_json(os.path.join(out, name + ".json"), {"archive_entry": k, "language": lang, "strings": rows})
        with open(os.path.join(out, name + ".txt"), "w", encoding="utf-8") as f:
            for r in rows:
                f.write("[%d] (%s)\n%s\n\n" % (r["id"], r["flags"], r["text"].replace("\f", "\n<page>\n")))
        index.append({"file": name + ".txt", "archive_entry": k, "language": lang, "strings": len(rows)})
    write_json(os.path.join(out, "index.json"), {
        "description": "main: menus, dialogue, level and room messages. extra: credits, character list, sound player titles.",
        "banks": index})
    return {"banks": len(index), "strings": sum(b["strings"] for b in index)}
