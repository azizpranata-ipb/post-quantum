"""Prepare a one-time retry scan of the problem rows of a finished scan.

Problem rows are:
  - every row whose status is not "ok" (timeout, tls_fail, tcp_fail,
    dns_fail), and
  - every row where Probe A and Probe B disagree (one says PQ, the other
    failed).

The script creates a separate folder with its own pqscan.exe, config.json,
ASN data and a domains.csv holding only those hosts (rows copied unchanged
from the study list). Running menu 2 in that folder writes the retry's own
results.csv and scan_metadata.json. The main results are never modified;
merge_retry.py combines both afterwards with documented rules.

Usage:
  python make_retry.py <dist folder> <new retry folder>
"""
import csv
import hashlib
import json
import os
import shutil
import sys


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


def main():
    dist, out = sys.argv[1], sys.argv[2]
    if os.path.exists(os.path.join(out, "domains.csv")):
        sys.exit(f"{out} already contains a domains.csv; choose a new folder")
    res_path = os.path.join(dist, "results.csv")
    dom_path = os.path.join(dist, "domains.csv")
    with open(res_path, encoding="utf-8-sig", newline="") as f:
        results = list(csv.DictReader(f))
    with open(dom_path, encoding="utf-8-sig", newline="") as f:
        rd = csv.reader(f)
        header = next(rd)
        dom_rows = {r[0]: r for r in rd}

    picked, reasons = [], {}
    for r in results:
        why = None
        if r["status"] != "ok":
            why = "status " + r["status"]
        elif (r["pq_kex_A"] == "yes") != (r["pq_supported_B"] == "yes"):
            why = f"probe disagreement (A={r['pq_kex_A'] or '-'}, B={r['pq_supported_B'] or '-'})"
        elif r["pq_supported_B"] == "yes" and r["pq_kex_A"] != "yes":
            why = "probe disagreement"
        if why:
            picked.append(r["domain"])
            reasons[r["domain"]] = why
    # Rows where A failed but B succeeded have status != ok and are already in.

    os.makedirs(os.path.join(out, "data"), exist_ok=True)
    with open(os.path.join(out, "domains.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\r\n")
        w.writerow(header)
        for d in picked:
            w.writerow(dom_rows[d])
    with open(os.path.join(out, "retry_reasons.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\r\n")
        w.writerow(["domain", "reason_in_main_scan"])
        for d in picked:
            w.writerow([d, reasons[d]])

    shutil.copy2(os.path.join(dist, "pqscan.exe"), out)
    shutil.copy2(os.path.join(dist, "config.json"), out)
    for name in ("ip2asn-v4.tsv.gz", "ip2asn-v6.tsv.gz"):
        src = os.path.join(dist, "data", name)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(out, "data", name))

    md = {
        "purpose": "one-time retry of problem rows of the main scan",
        "main_results_sha256": sha256(res_path),
        "study_domains_sha256": sha256(dom_path),
        "rows_selected": len(picked),
        "by_reason": {},
        "pqscan_exe_sha256": sha256(os.path.join(out, "pqscan.exe")),
    }
    for d in picked:
        k = reasons[d].split(" (")[0]
        md["by_reason"][k] = md["by_reason"].get(k, 0) + 1
    with open(os.path.join(out, "retry_plan.json"), "w", encoding="utf-8") as f:
        json.dump(md, f, indent=2)
    print(f"{len(picked)} rows -> {out}")
    print(json.dumps(md["by_reason"], indent=2))


if __name__ == "__main__":
    main()
