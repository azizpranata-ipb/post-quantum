"""Build the frozen study list from the candidate list (domains.csv).

Unit of analysis: the organisation. Each organisation contributes its main
site plus at most MAX_SUBS subdomains (critical sectors only; education
contributes the main site only).

Organisation rules (applied in this order):
  1. Every seed row (source starts with "seed:") is its own organisation,
     because it is named as a separate body in an official list. Seed rows
     with the same organisation name are merged.
  2. A government office with its own host directly under a regional or
     central government domain is its own organisation when its label is a
     known office label (OPD_LABELS), e.g. dinkes.semarangkota.go.id is the
     health office (health sector), semarangkota.go.id stays government.
  3. Otherwise the organisation is the registrable domain (x.go.id,
     x.co.id, x.com, ...).
  A host belongs to the nearest ancestor that is an organisation. All hosts
  of an organisation take the organisation's sector.

Selection:
  - Critical sectors other than government: every organisation (census).
  - Government: simple random sample of max(GOV_MIN, TARGET - others)
    organisations, so the critical total is at least TARGET.
  - Education (outside IIV scope, reported separately): random samples of
    EDU_QUOTA main domains per suffix, main site only.
  - Subdomains: random, preferring ones whose addresses differ from the main
    site's (a separate server is a separate measurement).
  All randomness comes from SEED, recorded in study_metadata.json.

Usage:
  python select_study.py <dist folder>            dry run: prints the plan
  python select_study.py <dist folder> --apply    writes the study files and
      replaces domains.csv (the candidate list is kept as
      domains_candidates_<timestamp>.csv)
"""
import concurrent.futures as cf
import csv
import datetime as dt
import hashlib
import json
import os
import random
import socket
import sys
from collections import Counter, defaultdict

SEED = 20261209
TARGET = 2000          # organisations in the 8 critical sectors (minimum)
GOV_MIN = 700          # government organisations, at least (researcher decision)
MAX_SUBS = 2           # subdomains per critical-sector organisation
# Education groups: university (.ac.id), school (.sch.id), pesantren
# (.ponpes.id or a seed row with sub_sector "pesantren", any suffix).
EDU_QUOTA = {"university": 300, "school": 150, "pesantren": 50}
CRITICAL = ["government", "finance", "energy", "transportation",
            "health", "ict", "food", "defense"]

# Office labels -> sector. Matched against the whole label or its start,
# only for the label directly under a .go.id organisation domain.
OPD_LABELS = {
    "health": ["dinkes", "dinaskesehatan", "kesehatan", "rsud", "rsu", "rsj",
               "rsia", "rskd", "puskesmas", "labkesda"],
    "food": ["distan", "dispertan", "pertanian", "dinaspangan", "dispangan",
             "dishanpan", "ketahananpangan", "dkpp", "dtph", "dtphp",
             "distanbun", "disbun", "disnak", "peternakan", "perkebunan"],
    "transportation": ["dishub", "perhubungan"],
    "energy": ["desdm", "dinasesdm", "esdm"],
    "ict": ["diskominfo", "kominfo", "dkominfo", "diskominfotik",
            "diskominfosantik", "kominfotik"],
}
# Labels that start like an office label but are not offices.
OPD_FALSE = set()  # manual fixes; matched exactly
# Label starts that look like an office label but are a different office.
OPD_FALSE_PREFIX = ["disnaker"]  # labour office, not livestock (disnak)

SLD = {"go", "co", "ac", "sch", "or", "net", "web", "my", "biz", "mil",
       "ponpes", "desa", "com", "edu", "gov", "org"}

HEADER = ["domain", "sector", "sub_sector", "organization", "source",
          "tranco_rank", "tag_method", "needs_review", "resolves",
          "discovered_at"]


def registrable(d):
    p = d.split(".")
    if len(p) >= 3 and p[-2] in SLD and len(p[-1]) == 2:
        return ".".join(p[-3:])
    return ".".join(p[-2:])


def suffix_of(d):
    p = d.split(".")
    if len(p) >= 3 and p[-2] in SLD and len(p[-1]) == 2:
        return ".".join(p[-2:])
    return p[-1]


def opd_sector(label):
    if label in OPD_FALSE or any(label.startswith(x) for x in OPD_FALSE_PREFIX):
        return None
    for sector, words in OPD_LABELS.items():
        for w in words:
            if label == w or (label.startswith(w) and (len(w) >= 4 or w.startswith("rs"))):
                return sector
    return None


def ancestors(d):
    p = d.split(".")
    return [".".join(p[i:]) for i in range(1, len(p) - 1)]


def addrs(host):
    try:
        return frozenset(a[4][0] for a in socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP))
    except OSError:
        return frozenset()


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


def load(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k in HEADER:
            r[k] = (r.get(k) or "").strip()
    return rows


def excluded_set(dist):
    p = os.path.join(dist, "discovery_metadata.json")
    try:
        md = json.load(open(p, encoding="utf-8"))
    except OSError:
        return set()
    out = set()
    for e in md.get("excluded_from_scanning") or []:
        out.add(e["domain"] if isinstance(e, dict) else str(e).split()[0])
    return out


def main():
    dist = sys.argv[1]
    apply = "--apply" in sys.argv
    rng = random.Random(SEED)
    cand_path = os.path.join(dist, "domains.csv")
    rows = load(cand_path)
    excl = excluded_set(dist)
    for r in rows:
        if r["domain"].endswith(".mil.id"):
            excl.add(r["domain"])
    by = {r["domain"]: r for r in rows}
    dropped = Counter()

    # ---- organisations -------------------------------------------------
    org_of_host = {}
    orgs = {}  # org_id -> dict(sector, name, main, hosts:set, kind)

    def new_org(oid, sector, name, kind, sub_sector=""):
        if oid not in orgs:
            orgs[oid] = {"sector": sector, "name": name, "kind": kind,
                         "sub_sector": sub_sector, "hosts": set()}
        return oid

    seed_name_org = {}
    for r in rows:
        if r["source"].startswith("seed:") or "seed:" in r["source"]:
            key = (r["organization"].lower() or r["domain"], registrable(r["domain"]))
            oid = seed_name_org.get(key)
            if oid is None:
                oid = new_org(r["domain"], r["sector"], r["organization"], "seed", r["sub_sector"])
                seed_name_org[key] = oid
            org_of_host[r["domain"]] = oid
            # A seed written as www.X and a discovered X are the same site
            # and the same organisation (avoids counting it twice, e.g.
            # www.pom.go.id as health and pom.go.id as government).
            if r["domain"].startswith("www."):
                bare = r["domain"][4:]
                if bare in by and bare not in org_of_host:
                    org_of_host[bare] = oid

    # OPD offices under .go.id
    for r in rows:
        d = r["domain"]
        if d in org_of_host or not d.endswith(".go.id"):
            continue
        reg = registrable(d)
        p = d.split(".")
        if len(p) < 4:
            continue
        label = p[-4]  # label directly under x.go.id
        sec = opd_sector(label)
        if sec:
            oid = ".".join(p[-4:])
            new_org(oid, sec, "", "office", "regional office")

    def resolve_org(d):
        if d in org_of_host:
            return org_of_host[d]
        if d in orgs:
            return d
        for a in ancestors(d):
            if a in org_of_host and org_of_host[a] == a:
                return a
            if a in orgs:
                return a
        return None

    for r in rows:
        d = r["domain"]
        if d in excl:
            dropped["excluded (never scanned)"] += 1
            continue
        oid = resolve_org(d)
        if oid is None:
            reg = registrable(d)
            sec = by[reg]["sector"] if reg in by else r["sector"]
            if sec == "unclassified" and r["sector"] != "unclassified":
                sec = r["sector"]
            oid = new_org(reg, sec, by[reg]["organization"] if reg in by else "", "domain",
                          by[reg]["sub_sector"] if reg in by else "")
        org_of_host[d] = oid
        orgs[oid]["hosts"].add(d)

    for oid, o in orgs.items():
        if o["sector"] == "unclassified":
            secs = Counter(by[h]["sector"] for h in o["hosts"] if by[h]["sector"] != "unclassified")
            if secs:
                o["sector"] = secs.most_common(1)[0][0]

    # ---- pools ---------------------------------------------------------
    pool = defaultdict(list)
    for oid, o in orgs.items():
        if o["sector"] in CRITICAL:
            pool[o["sector"]].append(oid)
        elif o["sector"] == "education":
            sfx = suffix_of(oid)
            grp = None
            if o["kind"] == "seed" and "pesantren" in o["sub_sector"].lower():
                grp = "pesantren"
            elif oid == registrable(oid):
                grp = {"ac.id": "university", "sch.id": "school", "ponpes.id": "pesantren"}.get(sfx)
            if grp:
                pool["edu:" + grp].append(oid)
            else:
                dropped["education host that is not a main .ac.id/.sch.id/.ponpes.id site"] += 1
        else:
            dropped["organisation unclassified (out of scope)"] += 1
    for k in pool:
        pool[k].sort()

    # Main host must resolve. Check candidates' main hosts now.
    def main_host(oid):
        o = orgs[oid]
        if oid in by and by[oid]["resolves"] == "yes":
            return oid
        if addrs(oid):
            return oid
        res = sorted(h for h in o["hosts"] if by[h]["resolves"] == "yes")
        return res[0] if res else None

    selected = {}
    plan = {}
    non_gov = [s for s in CRITICAL if s != "government"]
    with cf.ThreadPoolExecutor(32) as ex:
        allc = [oid for s in CRITICAL for oid in pool.get(s, [])]
        mains = dict(zip(allc, ex.map(main_host, allc)))
    for s in non_gov:
        ok = [o for o in pool.get(s, []) if mains[o]]
        dropped["organisation without a resolving host"] += len(pool.get(s, [])) - len(ok)
        selected[s] = ok
    n_nongov = sum(len(v) for v in selected.values())
    gov_ok = [o for o in pool.get("government", []) if mains[o]]
    dropped["organisation without a resolving host"] += len(pool.get("government", [])) - len(gov_ok)
    n_gov = min(len(gov_ok), max(GOV_MIN, TARGET - n_nongov))
    selected["government"] = sorted(rng.sample(gov_ok, n_gov))
    for s in CRITICAL:
        plan[s] = {"available": len(pool.get(s, [])), "selected": len(selected[s])}

    # Education: if a group has fewer organisations than its quota, its
    # empty slots go to the other groups in proportion to their quotas
    # (researcher decision: pesantren shortfall filled by universities and
    # schools).
    edu_cands = {g: [o for o in pool.get("edu:" + g, []) if o in by and by[o]["resolves"] != "no"]
                 for g in EDU_QUOTA}
    quota = dict(EDU_QUOTA)
    for _ in range(len(quota)):
        short = {g: quota[g] - len(edu_cands[g]) for g in quota if len(edu_cands[g]) < quota[g]}
        spare = sum(short.values())
        if not spare:
            break
        for g in short:
            quota[g] = len(edu_cands[g])
        room = {g: quota[g] for g in quota if g not in short and len(edu_cands[g]) > quota[g]}
        if not room:
            break
        tot = sum(room.values())
        give = {g: spare * room[g] // tot for g in room}
        for g in sorted(room, key=lambda g: -room[g])[: spare - sum(give.values())]:
            give[g] += 1  # remainder to the largest groups
        for g, n in give.items():
            quota[g] += n
    edu_sel = {}
    for g in EDU_QUOTA:
        take = sorted(rng.sample(edu_cands[g], min(quota[g], len(edu_cands[g]))))
        edu_sel[g] = take
        plan["education " + g] = {"available": len(edu_cands[g]), "selected": len(take),
                                  "quota": EDU_QUOTA[g], "quota_after_reallocation": quota[g]}

    # ---- subdomains ----------------------------------------------------
    out = []  # (domain, oid, role, sector)
    for s in CRITICAL:
        for oid in selected[s]:
            out.append((mains[oid], oid, "main", s))
    sub_jobs = {}
    for s in CRITICAL:
        for oid in selected[s]:
            subs = sorted(h for h in orgs[oid]["hosts"]
                          if h != mains[oid] and by[h]["resolves"] == "yes" and h not in orgs)
            if subs:
                sub_jobs[oid] = subs
    names = {mains[o] for o in sub_jobs} | {h for v in sub_jobs.values() for h in v}
    with cf.ThreadPoolExecutor(48) as ex:
        ips = dict(zip(names, ex.map(addrs, sorted(names))))
    sub_count = Counter()
    for oid in sorted(sub_jobs):
        subs = sub_jobs[oid][:]
        rng.shuffle(subs)
        m = ips.get(mains[oid], frozenset())
        def separate(h):  # shares no address with the main site
            return bool(ips.get(h)) and bool(m) and not (ips[h] & m)
        subs.sort(key=lambda h: 0 if separate(h) else 1)  # stable: keeps shuffle order
        for h in subs[:MAX_SUBS]:
            out.append((h, oid, "subdomain", orgs[oid]["sector"]))
            sub_count["different server" if separate(h) else "same server or unknown"] += 1
    for sfx in EDU_QUOTA:
        for oid in edu_sel[sfx]:
            out.append((oid, oid, "main", "education"))

    # ---- report --------------------------------------------------------
    crit_orgs = sum(len(v) for v in selected.values())
    edu_orgs = sum(len(v) for v in edu_sel.values())
    print(f"candidates: {len(rows)} hosts, {len(orgs)} organisations")
    print("plan (organisations):")
    for k, v in plan.items():
        print(f"  {k:24} {v}")
    print(f"critical organisations: {crit_orgs}, education: {edu_orgs}, total {crit_orgs + edu_orgs}")
    print(f"hosts to scan: {len(out)} (main {sum(1 for x in out if x[2]=='main')}, subdomains {sum(1 for x in out if x[2]=='subdomain')} {dict(sub_count)})")
    print("hosts by sector:", dict(Counter(x[3] for x in out)))
    print("offices split out as own organisation:",
          dict(Counter(o['sector'] for oid, o in orgs.items() if o['kind'] == 'office' and o['hosts'])))
    print("dropped:", dict(dropped))

    if not apply:
        print("\nDry run. Add --apply to write the files.")
        return

    ts = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d_%H%M%S")
    cand_copy = os.path.join(dist, f"domains_candidates_{ts}.csv")
    cand_hash = sha256(cand_path)
    os.replace(cand_path, cand_copy)

    with open(os.path.join(dist, "study_list.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\r\n")
        w.writerow(["domain", "org_id", "organization", "sector", "sub_sector", "role", "group", "org_kind", "source"])
        for d, oid, role, s in out:
            o = orgs[oid]
            src = by[d]["source"] if d in by else "added: main domain of organisation (resolved during selection)"
            w.writerow([d, oid, o["name"] or by.get(d, {}).get("organization", ""), s,
                        o["sub_sector"] or by.get(d, {}).get("sub_sector", ""), role,
                        "education" if s == "education" else "critical", o["kind"], src])

    with open(cand_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\r\n")
        w.writerow(HEADER)
        for d, oid, role, s in out:
            r = dict(by.get(d) or {k: "" for k in HEADER})
            r["domain"] = d
            r["sector"] = s
            if not r.get("sub_sector") or r["sub_sector"].startswith("hint:") or r["sub_sector"] in ("ct", "tranco"):
                r["sub_sector"] = orgs[oid]["sub_sector"] if not orgs[oid]["sub_sector"].startswith("hint:") else ""
            if not r.get("organization"):
                r["organization"] = orgs[oid]["name"]
            if not r.get("source"):
                r["source"] = "added: main domain of organisation"
            if not r.get("resolves"):
                r["resolves"] = "yes"
            w.writerow([r.get(k, "") for k in HEADER])

    md = {
        "created_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "script": "select_study.py",
        "script_sha256": sha256(os.path.abspath(__file__)),
        "random_seed": SEED,
        "target_critical_organisations": TARGET,
        "government_minimum": GOV_MIN,
        "max_subdomains_per_organisation": MAX_SUBS,
        "education_quota": EDU_QUOTA,
        "office_labels": OPD_LABELS,
        "candidate_file": os.path.basename(cand_copy),
        "candidate_sha256": cand_hash,
        "plan": plan,
        "hosts_selected": len(out),
        "subdomains": dict(sub_count),
        "dropped": dict(dropped),
        "study_domains_sha256": sha256(cand_path),
    }
    json.dump(md, open(os.path.join(dist, "study_metadata.json"), "w", encoding="utf-8"), indent=2)
    print(f"\nWrote study_list.csv, domains.csv (study list) and study_metadata.json.\nCandidate list kept as {os.path.basename(cand_copy)}")


if __name__ == "__main__":
    main()
