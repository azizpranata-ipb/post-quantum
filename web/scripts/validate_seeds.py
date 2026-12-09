"""Validate seed_*.csv files produced by the research agents.

Checks: header, sector value, domain syntax (same rules as pqscan's
Normalize), duplicates within and across files, study exclusions, empty
source, and DNS resolution (re-checked here, independently of the agents).
Writes cleaned copies to OUT_DIR and prints a report.
"""
import csv
import glob
import os
import re
import socket
import sys
from concurrent.futures import ThreadPoolExecutor

SEED_DIR, OUT_DIR = sys.argv[1], sys.argv[2]
HEADER = ["domain", "sector", "sub_sector", "organization", "source"]
EXCL_SUFFIX = ["mil.id"]
EXCL_DOMAIN = ["bin.go.id", "lemsaneg.go.id"]
EXCL_KW = ["intelijen", "intelkam", "baintelkam", "jamintel", "bais", "lemsaneg"]
LABEL = re.compile(r"^[a-z0-9_]([a-z0-9_-]{0,61}[a-z0-9_])?$")


def normalize(s):
    s = s.strip().strip("\"'").lstrip("﻿").lower()
    if "://" in s:
        s = s.split("://", 1)[1]
    s = re.split(r"[/?#]", s, 1)[0]
    s = s.rsplit("@", 1)[-1]
    s = s.split(":", 1)[0].rstrip(".")
    while s.startswith("*."):
        s = s[2:]
    labels = s.split(".")
    if len(labels) < 2 or not all(LABEL.match(l) for l in labels) or all(l.isdigit() for l in labels):
        return None
    return s


def has_suffix(d, suf):
    return d == suf or d.endswith("." + suf)


def excluded(d):
    if any(has_suffix(d, s) for s in EXCL_SUFFIX + EXCL_DOMAIN):
        return True
    toks = []
    for l in d.split("."):
        toks.append(l)
        toks += l.split("-")
    return any(t.startswith(k) for t in toks for k in EXCL_KW)


def resolves(d):
    for name in (d, "www." + d):
        try:
            socket.getaddrinfo(name, 443, proto=socket.IPPROTO_TCP)
            return True
        except OSError:
            pass
    return False


os.makedirs(OUT_DIR, exist_ok=True)
seen = {}
report = []
for path in sorted(glob.glob(os.path.join(SEED_DIR, "seed_*.csv"))):
    name = os.path.basename(path)
    expected_sector = name[len("seed_"):-len(".csv")]
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    problems = []
    if not rows or [h.strip().lower() for h in rows[0]] != HEADER:
        report.append(f"{name}: BAD HEADER {rows[0] if rows else '(empty)'}")
        continue
    good = []
    for i, r in enumerate(rows[1:], start=2):
        if not any(c.strip() for c in r):
            continue
        if len(r) != 5:
            problems.append(f"line {i}: {len(r)} columns")
            continue
        d = normalize(r[0])
        if not d:
            problems.append(f"line {i}: invalid domain {r[0]!r}")
            continue
        if r[1].strip() != expected_sector:
            problems.append(f"line {i}: sector {r[1]!r} != {expected_sector}")
            continue
        if excluded(d):
            problems.append(f"line {i}: {d} is EXCLUDED by study rules (removed)")
            continue
        if not r[4].strip():
            problems.append(f"line {i}: {d} has no source (removed)")
            continue
        if d in seen:
            problems.append(f"line {i}: {d} duplicate (first in {seen[d]})")
            continue
        seen[d] = name
        good.append([d, r[1].strip(), r[2].strip(), r[3].strip(), r[4].strip()])
    with ThreadPoolExecutor(20) as ex:
        ok = list(ex.map(lambda row: resolves(row[0]), good))
    kept = [row for row, k in zip(good, ok) if k]
    for row, k in zip(good, ok):
        if not k:
            problems.append(f"{row[0]} does not resolve now (removed)")
    with open(os.path.join(OUT_DIR, name), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\r\n")
        w.writerow(HEADER)
        w.writerows(kept)
    subs = {}
    for row in kept:
        subs[row[2]] = subs.get(row[2], 0) + 1
    report.append(f"{name}: {len(rows) - 1} rows in, {len(kept)} kept; by sub_sector {subs}")
    report += ["   - " + p for p in problems]
print("\n".join(report))
