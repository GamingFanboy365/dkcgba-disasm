#!/usr/bin/env python3
"""Extract the game's assets from your own ROM into extracted/<ver>/<kind>/.

    tools/extract.py <ver|all> [-o DIR] [--only kind,kind] [--skip kind,kind] [-j N] [--list]

Each kind is a module tools/extract_<kind>.py with extract(ver, outdir, log) -> summary dict. The output comes from the
ROM: git ignores extracted/, and it must not be committed. Every output folder has an index.json that describes its files.
Needs Pillow and numpy.
"""
import argparse
import importlib
import json
import os
import sys
import time
import traceback
from concurrent.futures import ProcessPoolExecutor

from common import REPO_ROOT, VERSIONS

KINDS = ["palettes", "sprites", "backgrounds", "audio", "text", "levels", "raw"]


def run(ver, kind, out):
    """one kind of one version; returns 1 if it failed"""
    os.makedirs(out, exist_ok=True)
    t = time.time()
    try:
        res = importlib.import_module("extract_" + kind).extract(ver, out, lambda m: None)
        print("[%s] %s: %s (%.0f s)" % (ver, kind, json.dumps(res), time.time() - t), flush=True)
        return 0
    except Exception:
        print("[%s] %s FAILED\n%s" % (ver, kind, traceback.format_exc()), flush=True)
        return 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ver", nargs="?", choices=VERSIONS + ("all",))
    ap.add_argument("-o", default=os.path.join(REPO_ROOT, "extracted"), help="output root (default: extracted/)")
    ap.add_argument("--only", default="", help="comma-separated kinds to run")
    ap.add_argument("--skip", default="", help="comma-separated kinds to leave out")
    ap.add_argument("-j", type=int, default=os.cpu_count() or 1, help="how many kinds to run at once (default: one per CPU)")
    ap.add_argument("--list", action="store_true", help="list the kinds")
    a = ap.parse_args()
    if a.list or not a.ver:
        for k in KINDS:
            print("%-12s %s" % (k, importlib.import_module("extract_" + k).__doc__.strip().split("\n")[0]))
        return 0
    only, skip = [[k for k in s.split(",") if k] for s in (a.only, a.skip)]
    for k in only + skip:
        if k not in KINDS:
            ap.error("unknown kind %r (have: %s)" % (k, ", ".join(KINDS)))
    jobs = [(ver, kind, os.path.join(a.o, ver, kind)) for ver in (VERSIONS if a.ver == "all" else [a.ver])
            for kind in KINDS if (not only or kind in only) and kind not in skip]
    with ProcessPoolExecutor(min(len(jobs), a.j) or 1) as pool:
        failed = sum(pool.map(run, *zip(*jobs))) if jobs else 0
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
