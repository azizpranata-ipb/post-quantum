"""Merge a retry scan (make_retry.py) into the main results.

Rules (one retry only; documented in the paper):
  1. Main row status != ok and retry status == ok  -> use the retry row.
  2. Main row status == ok but Probe B failed (A/B disagreement):
       use the retry row if the retry completed BOTH probes
       (status ok and pq_supported_B in yes/no without a B error);
       otherwise keep the main row.
  3. Every other row -> keep the main row (a retry never replaces an ok
     row with a failure).
The output has the 32 original columns plus:
  source_scan    main | retry
  main_status    status in the main scan
  retry_status   status in the retry (empty if the host was not retried)

Usage:
  python merge_retry.py <main results.csv> <retry results.csv> <output.csv>
"""
import csv
import hashlib
import json
import sys
from collections import Counter


def load(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        rd = csv.DictReader(f)
        return rd.fieldnames, list(rd)


def sha256(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def main():
    main_p, retry_p, out_p = sys.argv[1:4]
    header, main_rows = load(main_p)
    rh, retry_rows = load(retry_p)
    if rh != header:
        sys.exit("retry results have a different header")
    retry = {r["domain"]: r for r in retry_rows}
    out, rule = [], Counter()
    for m in main_rows:
        r = retry.get(m["domain"])
        row, src = m, "main"
        if r is not None:
            if m["status"] != "ok" and r["status"] == "ok":
                row, src = r, "retry"
                rule["1: failed in main, ok in retry"] += 1
            elif m["status"] == "ok" and r["status"] == "ok" and not r["error_B"] \
                    and r["pq_supported_B"] in ("yes", "no") \
                    and (m["error_B"] or m["pq_supported_B"] == ""):
                row, src = r, "retry"
                rule["2: probe B failed in main, both probes completed in retry"] += 1
            else:
                rule["3: main row kept (retry not better)"] += 1
        row = dict(row)
        row["source_scan"] = src
        row["main_status"] = m["status"]
        row["retry_status"] = r["status"] if r is not None else ""
        out.append(row)
    cols = header + ["source_scan", "main_status", "retry_status"]
    with open(out_p, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\r\n")
        w.writeheader()
        w.writerows(out)
    md = {
        "main_results_sha256": sha256(main_p),
        "retry_results_sha256": sha256(retry_p),
        "output_sha256": sha256(out_p),
        "rows": len(out),
        "rows_retried": len(retry),
        "rule_counts": dict(rule),
        "final_status": dict(Counter(r["status"] for r in out)),
    }
    with open(out_p.rsplit(".", 1)[0] + "_merge.json", "w", encoding="utf-8") as f:
        json.dump(md, f, indent=2)
    print(json.dumps(md, indent=2))


if __name__ == "__main__":
    main()
