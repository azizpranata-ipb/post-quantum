# pqscan — Post-Quantum TLS Readiness Scanner

pqscan measures whether websites use **post-quantum (hybrid ML-KEM) key exchange** in TLS. It was built for a study of Indonesian domains in the critical sectors of Perpres 82/2022 (Infrastruktur Informasi Vital).

It does three things:

1. It builds a list of Indonesian domains from public sources.
2. For each domain it performs two TLS handshakes, and nothing more.
3. It writes the results to CSV files that open in Excel.

It never sends HTTP requests, never logs in anywhere and never sends application data.

Version 1.0.5. It is built with Go 1.27.4 and needs no installation.

---

## 1. How to run it

1. Put `pqscan.exe` in its own folder, for example `D:\pq-study\`. Every file the program creates is placed in this folder.
2. Double-click `pqscan.exe`. A black console window opens with this menu:

   ```
     1) Discover domains  -> builds domains.csv
     2) Scan domains      -> reads domains.csv, writes results.csv
     3) Self test         -> checks the scanner against known hosts
     4) Exit
   ```

3. Type a number and press **Enter**.

**First start.** Windows may show "Windows protected your PC", because the program is not code-signed. Click **More info**, then **Run anyway**. On first start the program also creates `config.json` with default settings. Open it in Notepad and set `vantage_note` (see section 4) before you do a real scan.

### Recommended order of work

| Step | What you do | Result |
|---|---|---|
| 1 | Menu **3 (Self test)**. All checks should say PASS. | Confirms the scanner and your network behave correctly. |
| 2 | (Optional) Put your own lists in `seed_*.csv` files (see 2.3). | Your sector tags override the automatic ones. |
| 3 | Menu **1 (Discover)**. This takes 10–60+ minutes because crt.sh is slow. | `domains.csv`, `discovery_metadata.json` |
| 4 | Open `domains.csv` in Excel. Check the rows with `needs_review = yes`, and put corrections into a seed file (see 2.3). Run Discover again. | A reviewed domain list. |
| 5 | Menu **2 (Scan)**. | `results.csv`, `scan_metadata.json` |

### Stopping and resuming

- You can press **Ctrl+C** or close the window at any time.
- Every finished domain is written to `results.csv` the moment it is done, so finished work is never lost.
- Domains that were in progress when you stopped are not written. They are scanned again when you resume.
- To continue, choose **2 (Scan)** again and answer **R (Resume)**. Only domains that are not in `results.csv` yet are scanned.
- **N (New scan)** starts over. The old file is renamed to `results_archived_<date>.csv` and is not deleted.

**Do not keep `results.csv` open in Excel while scanning.** Excel locks the file, and the program cannot write to it. Open a copy instead.

### Files in the folder

| File | Made by | Content |
|---|---|---|
| `config.json` | first start | All settings (edit with Notepad) |
| `domains.csv` | Discover | Candidate domains with sector tags |
| `domains_backup_<date>.csv` | Discover | Previous `domains.csv`, kept when you run Discover again |
| `domains_candidates_<date>.csv`, `study_list.csv`, `study_metadata.json` | select_study.py | Full candidate list, the study list with organisation details, and how it was drawn (see 2.7) |
| `discovery_metadata.json` | Discover | Tranco list ID, crt.sh query log, seed files, counts |
| `results.csv` | Scan | One row per domain |
| `scan_metadata.json` | Scan | Tool and Go version, times, settings used, counts, dataset versions |
| `pqscan_log.txt` | all | Time-stamped log, including every excluded domain |
| `data\` | Discover / Scan | Cached downloads: Tranco list, IP-to-ASN data, collected CT names |
| `seed_*.csv` | you | Your own domain lists (optional) |

---

## 2. Domain discovery (menu 1)

### 2.1 Sources

**a) Tranco top-1M list**

- The program asks Tranco for the ID of the latest daily list (`https://tranco-list.eu/top-1m-id`).
- It downloads `https://tranco-list.eu/top-1m.csv.zip` and caches it as `data\tranco_<ID>.csv.zip`.
- It keeps every domain ending in `.id`. That covers bare `.id` and all second levels: `go.id`, `co.id`, `ac.id`, `or.id`, `sch.id`, `web.id`, `my.id`, `biz.id`, `net.id`, `desa.id`, `ponpes.id`, `mil.id`, and others.
- The rank is stored in `tranco_rank`.
- **Cite the list by its ID.** The permalink is `https://tranco-list.eu/list/<ID>/1000000`. The ID is recorded in `discovery_metadata.json`.

**b) Certificate Transparency (crt.sh)**

- For each pattern in `crtsh_patterns` (default `%.go.id` and `%.ponpes.id`), the program queries `https://crt.sh/?q=<pattern>&output=json&exclude=expired`. This returns certificates that have not expired.
- Every name in each certificate (`name_value`, which holds the SAN entries, plus `common_name`) is taken in.
- Each name then goes through these steps:
  - It is normalized (section 2.4). Wildcards are expanded: `*.x.go.id` becomes `x.go.id`.
  - One leading `www.` is removed, because the scanner tries `www.` itself.
  - Names whose first label is in `crtsh_drop_first_labels` are dropped. By default these are cPanel and mail service names such as `cpanel`, `webmail`, `mail` and `autodiscover`. They normally point to the same server as the main domain and would inflate the counts.
- **Reliability measures:**
  - The response is read as a stream, so names received before a dropped connection are kept. Such a query is marked `partial`.
  - Every accepted name is also written immediately to `data\ct_names_collected.txt`.
  - Failed queries are retried up to `crtsh_max_retries` times, with exponential backoff (30 s, 60 s, 120 s, …).
  - The program waits `crtsh_delay_between_queries_sec` between queries.
- **Splitting:** if a pattern fails or arrives only partially, the program splits it into one narrower query per child domain it already knows (from Tranco, seed files and partial CT results). For example, `%.go.id` becomes `%.kemenkeu.go.id`, `%.jakarta.go.id`, and so on, up to `crtsh_max_split_queries`.
- Every query, its status (`complete`, `partial`, `failed`, `skipped`), the number of attempts and the number of names are recorded in `discovery_metadata.json`. **Report the failed queries as a coverage limitation.**

**c) Seed files**

Every file named `seed_*.csv` in the program folder is merged in (see 2.3).

### 2.2 Automatic sector tagging

| Rule | sector | tag_method | needs_review |
|---|---|---|---|
| Seed file gives a sector | from the seed file | `seed` | no |
| Domain ends in `.go.id` | `government` | `suffix` | no |
| Domain ends in `.ac.id`, `.sch.id` or `.ponpes.id` | `education` (higher education, school or pesantren; comparison group, outside IIV scope) | `suffix` | no |
| Domain ends in `.mil.id` | `defense` (also **excluded from scanning**, see below) | `suffix` | no |
| A keyword matches (list in `config.json`) | suggested sector | `keyword` | **yes** |
| Nothing matches | `unclassified` | `none` | **yes** |

Order of precedence: seed, then suffix, then keyword. When more than one suffix rule matches, the longest suffix wins.

**How a keyword matches:**

- Only the labels to the left of the registry suffix are checked. In `rsudkotabogor.go.id` that is `rsudkotabogor`, never `go` or `id`.
- Each label is also split at `-`.
- There are three match types:
  - `"match": "token"`: the keyword must equal a whole label or a `-` part.
  - `"match": "prefix"`: the keyword may start a label.
  - `"match": "contains"`: the keyword may appear anywhere in a label. It is used only for long, distinctive words such as `syariah`, `asuransi`, `hosting` and `bandara`.
- Examples:
  - `rs` (token) matches `rs-premier.co.id` but not `persib.co.id`.
  - `rsu` (prefix) matches `rsudkotabogor.go.id`.
  - `syariah` (contains) matches `megasyariah.co.id`.
- The first matching keyword in the list wins. Food keywords come before transportation, so `garuda` (token) matches `garuda-indonesia.co.id` but not `garudafood.co.id`.
- **`.net.id` has no sector rule on purpose.** Not every `.net.id` domain is an ICT operator, and many ICT companies use `.com` or `.co.id`. ICT operators come from official lists (seed files) and keywords.
- **Keywords that were tested and removed** because they gave too many wrong matches: `food` (caught delivery apps and supermarkets, which are not food-security operators) and `network` (caught gambling and marketplace sites).

**Suffix and keyword together:** a `.go.id` domain whose keyword suggests another sector (for example `rsud…go.id`, a public hospital) keeps `sector = government`. The `sub_sector` column then shows the hint, for example `hint:health(rsu)`, and `needs_review = yes`, so you can decide.

**Excluded domains:**

Military networks and intelligence or state-cipher agencies are never contacted. This keeps the study clear of state-secret and defence legislation, for example UU 17/2011 on state intelligence. A domain is excluded when any of these rules matches:

| Rule (config.json) | Default | What it catches |
|---|---|---|
| `exclude_suffixes` | `mil.id` | All TNI / military domains |
| `exclude_domains` | `bin.go.id`, `lemsaneg.go.id` | Badan Intelijen Negara and the former state cipher agency, including all their subdomains |
| `exclude_label_keywords` | `intelijen`, `intelkam`, `baintelkam`, `jamintel`, `bais`, `lemsaneg` | Intelligence units in any domain, e.g. `intelkam.<x>.polri.go.id`, `jamintel.kejaksaan.go.id`. A keyword matches when a label of the name, or a `-`-separated part of a label, starts with it. |

- Excluded domains stay listed in `domains.csv`, so you can count them, but they are **never contacted**.
- Discovery lists each one with its reason in `discovery_metadata.json` → `excluded_from_scanning`. The scan writes them with `status = excluded` and the reason in `error_detail`, and logs them in `pqscan_log.txt`.
- On the test list (4,752 domains, Tranco 648YX) these rules excluded only the 8 `.mil.id` domains, and no ordinary site.
- **Defence sector coverage** therefore comes only from civilian bodies: the Ministry of Defence (kemhan.go.id) and the defence-industry companies (Pindad, PAL, PTDI, Len, Dahana). State this in the paper.
- Add organizations that ask to be left out (opt-out) to `exclude_domains`.
- The keyword list errs on the side of excluding too much. Check `excluded_from_scanning` after each discovery and report the number of excluded domains.

### 2.3 Seed files (your own lists)

Create a CSV file whose name starts with `seed_`, for example `seed_ojk_banks.csv`. Use these columns:

```
domain,sector,sub_sector,organization,source
bca.co.id,finance,banking,PT Bank Central Asia Tbk,OJK list 2026
https://www.pln.co.id/,energy,electricity,PT PLN (Persero),BUMN list
```

- `domain` can be a URL. It is normalized automatically.
- `sector` should use the same words as the automatic tags: `government`, `energy`, `transportation`, `finance`, `health`, `ict`, `food`, `defense`, `education`.
- `source` is stored as `seed:<your text>` in the `source` column of `domains.csv`. If it is empty, the file name is used.
- Files saved by Excel with `;` as the separator (Indonesian regional settings) are read correctly.
- **To correct automatic tags, put the corrections in a seed file and run Discover again.** Do not edit `domains.csv` directly, because Discover rewrites it.
- If you do filter `domains.csv` (for example to keep only `resolves = yes`), use Excel's filter, then **Save As → "CSV UTF-8 (Comma delimited)"**. Some tools drop empty cells when saving, which shifts the columns. Since version 1.0.4 the scan refuses such a file and tells you which lines are damaged. The old file is kept as `domains_backup_<date>.csv`.

### 2.4 Normalization

Every name, whatever its source, is processed as follows:

1. Trim spaces and quotes, and lowercase.
2. Remove the scheme (`https://`), user info, path, query, fragment and port.
3. Remove the trailing dot and any leading `*.` labels.
4. Reject IP addresses, empty labels, labels longer than 63 characters, labels that start or end with `-`, and characters other than `a-z 0-9 - _ .`.
5. Remove duplicates.

Internationalized names must be in punycode (`xn--…`). Certificates and Tranco already use punycode.

### 2.5 DNS check (optional)

- When `resolve_during_discovery` is true, each domain gets one A/AAAA lookup, and one more for `www.<domain>` if the first fails.
- `resolves = yes` means the domain or its `www.` name has an IPv4 or IPv6 address.
- Domains with `resolves = no` are still scanned, because DNS can change between discovery and scan.

### 2.6 domains.csv columns

| Column | Meaning |
|---|---|
| `domain` | Normalized domain name |
| `sector` | `government`, `energy`, `transportation`, `finance`, `health`, `ict`, `food`, `defense`, `education`, or `unclassified` |
| `sub_sector` | Optional detail, or a review hint such as `hint:health(rsu)` |
| `organization` | From seed files (empty otherwise) |
| `source` | Where the domain was found, joined with `+`: `tranco`, `ct`, `seed:<label>`. Example: `tranco+ct` means it was found in both. (Versions up to 1.0.2 used `;`, which Excel with Indonesian regional settings splits into extra columns.) |
| `tranco_rank` | Rank in the Tranco list (empty if not in Tranco) |
| `tag_method` | `seed`, `suffix`, `keyword` or `none` (see 2.2) |
| `needs_review` | `yes` if the sector is a guess that a human should confirm |
| `resolves` | `yes`, `no`, or `unchecked` (DNS check off or interrupted) |
| `discovered_at` | UTC time (ISO 8601) when the domain first appeared in a discovery run. The value is kept across runs. |

### 2.7 The study list (select_study.py)

Discover produces a *candidate* list. The list that is scanned for the paper is drawn from it by `select_study.py` (Python 3, in this folder; also in `pqscan/scripts/`). It replaces `domains.csv` with the study list and keeps the candidates as `domains_candidates_<date>.csv`.

**Do not run Discover (menu 1) again after this step**, because Discover rewrites `domains.csv` with the full candidate list. If that happens, the study list can be rebuilt exactly: put the candidate file back as `domains.csv` and run `python select_study.py . --apply` (same seed, same result).

Rules (also recorded in `study_metadata.json`):

- **Unit of analysis: the organisation.** Every seed row is an organisation, because it is named as a separate body in an official list. A government office with its own host directly under a `.go.id` domain is its own organisation in its functional sector when its label is a known office label, for example `dinkes.*` or `rsud*` → health, `distan*`/`dkpp*` → food, `dishub*` → transportation, `esdm*` → energy, `diskominfo*` → ICT. Every other host belongs to its registrable domain (`x.go.id`, `x.co.id`, `x.com`). All hosts of an organisation take its sector.
- **Hosts per organisation:** the main site plus at most 2 subdomains, drawn at random and preferring subdomains whose addresses differ from the main site's. Education organisations contribute the main site only.
- **Critical sectors:** every organisation in finance, energy, transportation, health, ICT, food and defense (a census of the official lists and of what discovery found). Government is a random sample of 700 organisations.
- **Education (outside the IIV scope, reported separately):** random samples of 300 universities (`.ac.id`), 150 schools (`.sch.id`) and 50 pesantren (`.ponpes.id`). If a group has fewer organisations than its quota, its slots go to the other groups.
- Unclassified organisations, excluded domains and organisations without a resolving host are not selected.
- All random draws use the fixed seed in `study_metadata.json` (20261209), so the same candidate file always gives the same study list.

Files: `study_list.csv` gives, for every scanned host, its `org_id`, `organization`, `sector`, `role` (`main` or `subdomain`), `group` (`critical` or `education`) and how the organisation was formed. Join it with `results.csv` on `domain` to report results per organisation, per host and per server.

The first study list (9 December 2026) has 2,621 organisations (2,121 critical, 500 education) and 3,417 hosts.

---

## 3. Scan (menu 2)

### 3.1 What happens for each domain

1. **Exclusion check.** Excluded domains get `status = excluded` and are not contacted.
2. **DNS.**
   - The program sends recursive queries for A and AAAA records directly to the computer's configured DNS servers, or to `dns_servers` if you set them.
   - It records the full **CNAME chain**. Windows' own resolver only reports the final name.
   - All addresses go into `all_ips`, IPv4 first.
3. **Connecting.**
   - The program connects to TCP port 443 of the first address (IPv4 preferred). If TCP fails, it tries the next address, up to `max_ips_per_host` (default 2).
   - **www fallback:** if no address of the bare domain accepts a TCP connection (DNS failure, refused or timed out), the same is tried for `www.<domain>`. `host_scanned` shows which name was used.
   - A **TLS failure on the bare domain does not trigger the fallback**, because it is a real result about that server.
4. **Probe A** (browser-like) on the connected address, then **Probe B** on **the same address**. Each probe uses a new TCP connection.
5. **Certificate analysis.** It uses the certificate from Probe A, or from Probe B if A failed, and is done offline (section 3.4).
6. **ASN and CDN classification** of the connected address (sections 3.5 and 3.6).

### 3.2 The two TLS probes (exact parameters)

Both probes are full handshakes made with the Go 1.27.4 `crypto/tls` client.

- **Session resumption is disabled.** No session cache and no tickets are used, so every handshake is a full one.
- **Certificate checking is switched off during the handshake** (`InsecureSkipVerify`), so a bad certificate never stops data collection. It is checked afterwards (section 3.4).
- **Data sent:** after the handshake the client sends `close_notify` and closes the connection. No application data is sent or read.
- **SNI** is the scanned host name.
- **ALPN** offers `h2` and `http/1.1`, as browsers do. No HTTP is sent.

**Probe A — browser-like. It answers "is real traffic protected today?"**

| Item | Value |
|---|---|
| Versions | TLS 1.2 and TLS 1.3 |
| supported_groups (in this order) | X25519MLKEM768 (0x11EC), X25519, secp256r1 (P-256), secp384r1 (P-384) |
| key_share | **X25519MLKEM768 and X25519** (two shares, like Chrome) |
| TLS 1.3 suites | Go's defaults: TLS_AES_128_GCM_SHA256, TLS_AES_256_GCM_SHA384, TLS_CHACHA20_POLY1305_SHA256 |
| TLS 1.2 suites | ECDHE-ECDSA/RSA with AES-GCM, ChaCha20-Poly1305 and AES-CBC-SHA, plus the RSA key-exchange suites still offered by Chrome and Firefox: TLS_RSA_WITH_AES_128/256_GCM_SHA256/384 and TLS_RSA_WITH_AES_128/256_CBC_SHA. The exact list is in `scan_metadata.json` → `probe_A`. |

Notes:

- Since Go 1.24, the order of `CurvePreferences` is ignored. Go applies its own internal order, which is X25519MLKEM768, then X25519, then P-256, then P-384. This was checked in the Go 1.27.4 source (`crypto/tls/defaults.go`, `curvePreferenceOrder`).
- The two key shares were checked in `crypto/tls/handshake_client.go`: hybrid groups produce a fallback X25519 share when X25519 is enabled.
- The RSA key-exchange suites are included so that legacy servers browsers can still reach are not wrongly recorded as `tls_fail`.

**Results recorded from Probe A:**

- `tls_version_A` is the negotiated version.
- `kex_group_A` is read from `tls.ConnectionState.CurveID`, a field added in Go 1.25.
  - For TLS 1.2 ECDHE, `CurveID` holds the curve. This was confirmed by a unit test against a local TLS 1.2 server.
  - For TLS 1.2 RSA key exchange, `CurveID` is 0. This is reported as `RSA-kex`, which was also confirmed by a unit test and by the self-test host `static-rsa.badssl.com`.
- `pq_kex_A = yes` if the group is a hybrid ML-KEM group: X25519MLKEM768, SecP256r1MLKEM768, SecP384r1MLKEM1024 or MLKEM1024. Only X25519MLKEM768 is offered, so in practice it is that one.

**Probe B — ML-KEM only. It answers "can the server do it at all?"**

| Item | Value |
|---|---|
| Versions | TLS 1.3 only |
| supported_groups | X25519MLKEM768 only |
| key_share | X25519MLKEM768 only (Go drops the X25519 fallback share when X25519 is not enabled) |

- `pq_supported_B = yes` only if the handshake completed **and** `CurveID == X25519MLKEM768`.
- Otherwise the value is `no`, and `error_B` gives the reason. The typical reason is `tls_fail: server alert: handshake failure`, which is the server's TLS alert 40, "no common group".
- Probe B can say `yes` when Probe A says `no`. That would be a server that supports ML-KEM but prefers a classical group.

**Why Probe A's group depends on key shares (important for interpretation).** When a server does not support ML-KEM, which classical group it picks depends on which key shares the client sent.

- In this study's test scan, `pln.co.id` chose **X25519** for pqscan, because pqscan sends an X25519 share as Chrome does.
- OpenSSL 3.5.6 sending only an ML-KEM share got **P-256**, after a HelloRetryRequest.
- OpenSSL configured with the same two shares as pqscan (`-groups '*X25519MLKEM768:*X25519:P-256:P-384'`) got X25519, exactly like pqscan.

So `kex_group_A` describes what a Chrome-like client negotiates. `pq_kex_A` and `pq_supported_B` do not depend on this.

### 3.3 Status and retry rules

| `status` | Meaning |
|---|---|
| `ok` | Probe A completed a TLS handshake |
| `tls_fail` | TCP connected, but Probe A's handshake failed (alert, reset, not TLS). See `error_detail`. |
| `timeout` | TCP connect (5 s) or TLS handshake (10 s) timed out, also after the retry |
| `tcp_fail` | TCP connection refused, reset or unreachable |
| `dns_fail` | No A/AAAA record (NXDOMAIN, no data, SERVFAIL or DNS timeout) for the domain or for `www.<domain>` |
| `excluded` | Not contacted (excluded suffix or domain) |
| `isp_blocked` | DNS sent us to an ISP / government **block page** (for example `internetpositif.id`), not to the real server. The real site was not measured, so the TLS and PQ columns are left empty. `error_detail` says what the block server answered. Count these rows separately and leave them out of PQ percentages. |

**Block-page detection.** Indonesian ISP resolvers answer blocked names (gambling, piracy; often hijacked `go.id` subdomains) with the address of a block-page server. A row becomes `isp_blocked` when the connected address is in `blockpage_ips`, or when the server's certificate is for a name in `blockpage_cert_names` (and the domain itself is not that name). Both lists are in `config.json`; add an address or name there if you find a new block page.

- A timeout is retried **once**, on the same address. Refusals and TLS failures are **not** retried.
- If neither the domain nor `www.` connects, the row reports the attempt that got furthest. All individual failures are listed in `error_detail`, separated by `|`.
- When the www fallback was used, `error_detail` starts with `fallback used after:` followed by the reason the bare domain failed.

### 3.4 Certificate verification

The certificate chain is checked **after** the handshake. It is checked **offline** and in the same way on every machine:

- **Trust store:** the Mozilla CA store as published by the curl project (`https://curl.se/ca/cacert.pem`), embedded in pqscan.exe.
  - Versions 1.0.0 to 1.0.5 contain "Certificate data from Mozilla as of: Thu Dec 3 04:12:02 2026 GMT", 113 root certificates, file SHA-256 `e356a5219f234da64b8589947e3a6f1ed9fc0906358c8d354d804bf3c0ff2f12`. This is also recorded in `scan_metadata.json` → `root_store`.
  - The Windows certificate store is **not** used. Windows may download missing intermediates and roots over HTTP, which would break the no-HTTP rule and make results depend on the machine.
- **Chain:** only the certificates the server sent are used. There is no AIA fetching. Go's `x509.Verify` checks validity at scan time and the serverAuth extended key usage.
- **Host name:** checked separately against `host_scanned`, so a certificate that is both expired and for the wrong name shows both errors.
- **Revocation (OCSP/CRL) is not checked.**

`cert_verify_error` codes (several are joined with `; `):

| Code | Meaning |
|---|---|
| `expired: leaf expired <date>` / `not_yet_valid` | Outside the validity period |
| `hostname_mismatch: certificate is valid for …` | The name does not match. The first names the certificate covers are shown. |
| `self_signed` | Issuer equals subject and the certificate's own key verifies its signature |
| `unknown_authority: … incomplete chain …` | The server did not send the intermediate certificate. Browsers often still accept such sites because they fetch the missing intermediate via AIA. Treat this category separately. |
| `unknown_authority: chain does not lead to a Mozilla-trusted root` | Private CA, or a root not trusted by Mozilla |
| `incompatible_usage` | Certificate not valid for TLS server authentication |

The other certificate columns come from the leaf certificate:

- **Key type and size:** `RSA` + bits, `ECDSA` + curve, `Ed25519`, `ML-DSA` + parameter set (recognized by the FIPS 204 OIDs 2.16.840.1.101.3.4.3.17/18/19), or `other` + OID.
- **Signature algorithm:** the algorithm used to sign the leaf certificate.
- **Issuer:** O and CN of the issuer.
- **Validity dates:** UTC.
- **Days remaining:** whole days until `notAfter`. The value is negative if the certificate has expired.

### 3.5 Network and hosting

- `ip_connected` is the address the probes actually used. `all_ips` lists all resolved addresses, separated by spaces, IPv4 first.
- **ASN:** offline lookup in the free iptoasn.com database (`ip2asn-v4.tsv.gz` and `ip2asn-v6.tsv.gz`). It is downloaded once into `data\` and then reused.
  - It is not downloaded again unless `asn_refresh_days` is above 0, or you delete the files.
  - The download time and SHA-256 are recorded in `scan_metadata.json` → `asn_datasets`.
  - No per-IP online lookups are made.
  - Address ranges marked "Not routed" give an empty ASN.

### 3.6 CDN detection (no HTTP requests)

The provider is found from two independent pieces of evidence:

1. **CNAME:** each name in the CNAME chain is compared, in chain order, with `cdn_cname_patterns` in config order.
   - A pattern containing a dot matches the name itself or any name ending in `.<pattern>`. For example, `akamaiedge.net` matches `e1.a.akamaiedge.net` but not `notakamaiedge.net`.
   - A pattern without a dot matches as a substring. For example, `cloudflare`.
2. **ASN:** the connected address's ASN is looked up in `cdn_asns`.
   - This list deliberately contains **only ASNs used (almost) exclusively for CDN or reverse-proxy service** (Cloudflare, Akamai, Fastly, Imperva, CDN77 and others).
   - **Amazon (16509), Google (15169, 396982) and Microsoft (8075) are not listed**, because these networks also host ordinary origin servers. CloudFront, Google and Azure CDNs are therefore recognized only by their CNAME.

| `cdn_evidence` | Meaning |
|---|---|
| `both` | CNAME and ASN both match. If they name different providers, `cdn_provider` shows `CNAME-provider / ASN-provider`. |
| `cname` | Only the CNAME chain matches |
| `asn` | Only the ASN matches. This is typical for Cloudflare-proxied domains, which have no CNAME. |
| `none` | Neither matches |

The CNAME chain itself is stored in the extra column `cname_chain`, so every classification can be checked.

### 3.7 results.csv columns

| Column | Meaning |
|---|---|
| `domain` | Domain from `domains.csv` |
| `host_scanned` | Name actually used for SNI and certificate checks (`domain` or `www.domain`) |
| `sector`, `sub_sector` | Copied from `domains.csv` at scan time |
| `scan_time_utc` | When the scan of this domain started (UTC, ISO 8601) |
| `status` | See 3.3 |
| `error_detail` | Reason for a failure, and/or which fallback was used |
| `tls_version_A` | `TLS1.3` or `TLS1.2` (Probe A) |
| `kex_group_A` | Negotiated group in Probe A: `X25519MLKEM768`, `X25519`, `P-256`, `P-384`, `RSA-kex` (TLS 1.2 RSA key transport) |
| `pq_kex_A` | `yes` if Probe A negotiated hybrid ML-KEM |
| `pq_supported_B` | `yes` if the server completed a TLS 1.3 handshake offering only X25519MLKEM768 |
| `error_B` | Why Probe B failed |
| `cert_key_type` | `RSA`, `ECDSA`, `Ed25519`, `ML-DSA`, `other` |
| `cert_key_size_or_curve` | RSA bits (e.g. `2048`), curve (`P-256`), or ML-DSA parameter set |
| `cert_sig_algorithm` | Signature algorithm of the leaf certificate, e.g. `SHA256-RSA`, `ECDSA-SHA384` |
| `cert_issuer_org`, `cert_issuer_cn` | Issuer organization and common name |
| `cert_not_before`, `cert_not_after` | Validity period (UTC) |
| `cert_days_remaining` | Whole days left at scan time (negative = expired) |
| `cert_verify_ok` | `yes` if the chain is valid against the Mozilla roots **and** the host name matches |
| `cert_verify_error` | See 3.4 |
| `ip_connected` | Address used for both probes |
| `all_ips` | All resolved addresses (space-separated, IPv4 first) |
| `asn`, `asn_org` | Autonomous system of `ip_connected` (iptoasn.com) |
| `cdn_provider`, `cdn_evidence` | See 3.6 |
| `handshake_ms_A`, `handshake_ms_B` | Milliseconds from TCP-connected to handshake complete (excludes DNS and TCP setup). Only filled for successful handshakes. |
| `cipher_suite_A` | *(extra)* Cipher suite negotiated in Probe A |
| `cname_chain` | *(extra)* CNAME chain used for CDN detection (`a > b > c`) |

Empty cells mean "not applicable / not reached". For example, all certificate columns are empty when no handshake succeeded.

The file is UTF-8 with a BOM and uses Windows line endings, so Excel opens it correctly.

### 3.8 scan_metadata.json

The file records:

- The tool version, the Go version and the platform.
- Your `vantage_note`.
- The overall start and end time.
- **Every scan session** (a resumed scan has several), with its shuffle seed and number of rows written.
- The SHA-256 of the `domains.csv` that was scanned.
- The total number of domains, and counts by `status`, `pq_kex_A` and `pq_supported_B`.
- The DNS servers used.
- The root store version.
- The ASN dataset versions.
- The exact offer of both probes.
- **The complete configuration used.**

**Before publishing it, check the `dns_servers` entry.** It may contain a private LAN address of your router.

---

## 4. Editing config.json safely

Open `config.json` with Notepad. Rules:

- Change only the value after the colon. Keep quotes around text, and no quotes around numbers or `true`/`false`.
- Keep the commas between entries, and do not add a comma after the last entry of a list or block.
- If the program says "config.json is not valid JSON", fix the line it names, or delete `config.json` to get the defaults back.
- Values outside safe limits are corrected automatically, and a message tells you so.

| Setting | Default | Meaning |
|---|---|---|
| `vantage_note` | "EDIT ME…" | Free text describing **where the scan was run from**: city, ISP, connection type, and whether the network has a filtering firewall. It changes nothing in the scan; it is copied into `scan_metadata.json` so the paper can report the vantage point. Example: `"Jakarta, Indihome fibre, office network behind Sangfor firewall"` |
| `blockpage_cert_names` | internetpositif.id, aduankonten.id, trustpositif…, uzone.id | Certificate names of known block pages (suffix match). See 3.3. |
| `blockpage_ips` | 36.86.63.185 | Addresses of known block-page servers. See 3.3. |
| `concurrency` | 10 | Parallel workers. **Hard maximum 50.** |
| `delay_between_connections_ms` | 200 | Minimum pause before every new TCP connection, per worker. A random 0–50 % is added. Minimum 50. |
| `tcp_timeout_sec` / `tls_timeout_sec` / `dns_timeout_sec` | 5 / 10 / 5 | Timeouts |
| `retries_on_timeout` | 1 | Retries after a timeout (0 or 1). Never on refusal. |
| `try_www_fallback` | true | Try `www.<domain>` if the bare domain does not connect |
| `max_ips_per_host` | 2 | How many resolved addresses to try for TCP |
| `port` | 443 | TCP port |
| `random_seed` | 0 | 0 = new random order each session (the seed used is recorded). Any other number gives a fixed, reproducible order. |
| `dns_servers` | `[]` | Empty = the computer's DNS servers. Example: `["1.1.1.1", "8.8.8.8"]` |
| `exclude_suffixes` | `["mil.id"]` | Never contacted |
| `exclude_domains` | `["bin.go.id", "lemsaneg.go.id"]` | Never contacted, including subdomains. Add opt-out requests here, and keep the default entries. |
| `exclude_label_keywords` | `["intelijen", "intelkam", "baintelkam", "jamintel", "bais", "lemsaneg"]` | Never contacted if a label of the name starts with one of these words (section 2.2) |
| `csv_delimiter` | `","` | Use `";"` if Excel shows everything in one column. Existing files keep their delimiter. |
| `suffix_rules` | go.id, ac.id, mil.id | Suffix to sector rules |
| `keyword_hints` | about 160 entries | `keyword`, `sector`, `sub_sector`, `match` (`token`, `prefix` or `contains`) |
| `discovery.crtsh_patterns` | `["%.go.id", "%.ponpes.id"]` | crt.sh patterns. `%` is the wildcard. Add e.g. `"%.co.id"` with care, because it is very large. |
| `discovery.crtsh_*` | see file | Timeout (180 s), retries (3), backoff (30 s), delay (5 s), splitting, dropped first labels |
| `discovery.resolve_during_discovery` | true | DNS check during discovery |
| `discovery.http_user_agent` | pqscan/1.0 … | Sent only to Tranco, crt.sh and iptoasn.com downloads. You may add a contact address here. |
| `iptoasn_v4_url` / `iptoasn_v6_url` | iptoasn.com | ASN data source |
| `asn_refresh_days` | 0 | 0 = never download again automatically (reproducible). For example 30 = refresh when older than 30 days. |
| `cdn_cname_patterns` / `cdn_asns` | see file | CDN rules (section 3.6) |

---

## 5. Self test (menu 3)

The self test scans public reference hosts through **exactly the same code** as a real scan and prints `expected` next to `actual`.

| Host | Checks |
|---|---|
| cloudflare.com | TLS 1.3, X25519MLKEM768 in A and B, valid certificate, CDN = Cloudflare |
| www.google.com | TLS 1.3, X25519MLKEM768 in A and B, valid certificate |
| pq.cloudflareresearch.com | PQ in A and B |
| tls-v1-2.badssl.com:1012 | TLS 1.2 only, so no PQ in A and B fails |
| expired.badssl.com | handshake ok, `expired` |
| wrong.host.badssl.com | handshake ok, `hostname_mismatch` |
| self-signed.badssl.com | handshake ok, `self_signed` |
| untrusted-root.badssl.com | handshake ok, `unknown_authority` |
| incomplete-chain.badssl.com | handshake ok, `incomplete chain` |
| rsa2048.badssl.com / ecc256.badssl.com | key type and size |
| static-rsa.badssl.com | TLS 1.2 RSA key exchange, so `RSA-kex`, no PQ |

All 12 checks passed on 2026-12-08 with versions 1.0.0, 1.0.1 and 1.0.2. These hosts are run by third parties and can change. A FAIL means "look at this", not automatically "the scanner is broken". Run the self test before every measurement campaign, and keep a screenshot for your records.

---

## 6. Methodology summary (for a methods section)

Adapt the text below. The values in angle brackets come from `discovery_metadata.json` and `scan_metadata.json`.

> **Domain discovery.** Candidate domains were drawn from the Tranco top-1M list (list ID <ID>, retrieved <date>), retaining all names under the `.id` ccTLD, and from Certificate Transparency logs queried through crt.sh for unexpired certificates matching <patterns> (retrieved <date>; <n> of <m> queries completed, see limitations). Names were lowercased; scheme, path, port, trailing dot and wildcard labels were removed; a single leading `www.` label was removed; and names beginning with service labels typical of cPanel/mail certificates (cpanel, webmail, mail, autodiscover, …) were discarded. Researcher-curated seed lists (<sources>) were merged, and their sector labels took precedence. Domains were assigned to the critical sectors of Perpres 82/2022 by registry suffix (`.go.id` → government administration; `.ac.id`, `.sch.id`, `.ponpes.id` → education, as an out-of-scope comparison group) and otherwise by manually reviewed keyword suggestions. Domains under `.mil.id`, and domains of intelligence and state-cipher agencies, were excluded from scanning.
>
> **Measurement.** Scans were performed from a single vantage point (<vantage note>) between <start> and <end> using pqscan <version> (Go <go version> `crypto/tls`). For each domain, A/AAAA records and the CNAME chain were resolved through <DNS servers>. A TCP connection was made to port 443 of the first resolved address (IPv4 preferred; up to two addresses tried). If no address accepted a connection, `www.<domain>` was tried. Two full TLS handshakes were performed on the same address, without session resumption and without application data. Probe A emulated a current browser: it offered TLS 1.2–1.3 with the groups X25519MLKEM768, X25519, secp256r1 and secp384r1, sent key shares for X25519MLKEM768 and X25519, and offered browser-equivalent TLS 1.2 cipher suites. The negotiated group was read from `tls.ConnectionState.CurveID`. Probe B offered TLS 1.3 with X25519MLKEM768 as the only supported group and key share. Server support was recorded only if the handshake completed with that group. Timeouts were 5 s (TCP) and 10 s (TLS), with one retry after a timeout. Domain order was randomized and each of <concurrency> workers paused ≥ 200 ms before each new connection. Certificates were collected without verification during the handshake and then validated offline against the Mozilla root store (certdata as of <date>) using only server-supplied intermediates, with separate host-name verification. Revocation was not checked. Connected addresses were mapped to origin ASNs with the iptoasn.com dataset (retrieved <date>). CDN fronting was inferred from CNAME-chain patterns and a list of CDN-dedicated ASNs.
>
> **Validation.** The classification logic was checked with unit tests against local TLS servers (hybrid PQ, classical TLS 1.3, TLS 1.2 ECDHE, TLS 1.2 RSA key exchange, refusals, silent servers, invalid certificates) and against public reference hosts (Cloudflare, Google, badssl.com) before each campaign. Negotiated groups for a sample of domains matched OpenSSL 3.5.6 configured with identical key shares.

---

## 7. Responsible scanning

These rules are enforced in the code, not just in the settings:

- At most 50 parallel workers (default 10).
- At least 50 ms (default 200 ms, plus random jitter) between new connections per worker.
- Randomized domain order, so one network does not receive bursts.
- At most one retry, and only after a timeout.
- Handshake only, then close.
- Military (`.mil.id`) and intelligence / state-cipher agency domains are excluded by default (section 2.2).
- An opt-out list (`exclude_domains`).

These exclusions reduce legal risk but are not legal advice. Before the full campaign, ask your institution's ethics committee or legal office to confirm the scope. If you have an older `config.json` from before version 1.0.1, delete it, so that the new default exclusions are written.

**Giving operators a way to contact you.** TLS has no User-Agent header, so a server administrator who sees your handshakes only sees your IP address. Researchers usually make that address identify itself:

1. **Reverse DNS (PTR record).** Ask the operator of your scanning IP address (your university network team, or your ISP or cloud provider) to set its PTR record to a descriptive name, such as `pq-research-scanner.<your-university>.ac.id`. An administrator who runs `nslookup <your IP>` then sees who you are.
2. **A small information page.** Run a web server on the scanning machine's IP on port 80 that shows one page: who you are, the purpose of the study, that only TLS handshakes are made, and how to opt out (an e-mail address). This is the practice of large research scanners such as ZMap/Censys-style studies.
3. Optionally, tell the national CSIRT (BSSN / ID-SIRTII) and your institution's ethics committee before a large scan. Add opted-out domains to `exclude_domains`.

---

## 8. Known limitations

- **CDN edge vs origin server.** For a domain behind a CDN or reverse proxy (Cloudflare, Akamai, Imperva, …), the TLS handshake is with the CDN edge, not the organization's own server. `pq_kex_A = yes` then shows the CDN's configuration and says nothing about the connection between the CDN and the origin. Report results with and without CDN-fronted domains (`cdn_evidence != none`).
- **CDN detection is heuristic.** CloudFront, Google Cloud and Azure CDNs are found only by CNAME, because their ASNs also host ordinary servers. An apex domain served through an ALIAS/ANAME record on these clouds may therefore show `cdn_evidence = none`.
- **Single vantage point.** Results reflect one network location at one time. Anycast, geo-DNS and load balancers can give other answers elsewhere. Only the first reachable address of each name is probed, so other servers behind the same name may differ.
- **The client is Go, not Chrome.** Probe A offers the same groups and key shares as current Chrome, but Go's ClientHello differs in other details (no GREASE, different extension order, no post-handshake features). A few servers or middleboxes that fingerprint clients might treat it differently.
- **Coverage of discovery.** Tranco ranks popular sites and under-represents small regional government and organization domains. crt.sh coverage depends on the logs it indexes and on query success, because large patterns such as `%.go.id` often time out. Domains that only use private CAs, or have no HTTPS at all, do not appear in CT. Failed and partial queries are listed in `discovery_metadata.json`.
- **Keyword tagging is only a suggestion.** Every keyword-based tag has `needs_review = yes` and must be checked by hand (or replaced by seed lists) before sector-level results are reported.
- **Certificate checks are stricter than browsers in one respect.** There is no AIA fetching of missing intermediates, which is reported as `incomplete chain`. There is also no revocation checking. Results are against the Mozilla root store, not the Windows or Apple stores.
- **Only port 443 and HTTPS-style TLS.** Mail servers, APIs on other ports, QUIC/HTTP-3 and mobile-app back ends are not measured in version 1.
- **IPv6.** IPv4 addresses are always tried first. An IPv6 address is tried only when a name has fewer IPv4 addresses than `max_ips_per_host` and those failed at TCP level. That attempt succeeds only if the scanning machine has IPv6 connectivity.

---

## 9. Rebuilding from source (reproducibility)

The source code is in the `pqscan` folder next to this distribution. It needs the Go toolchain 1.27.4.

```
cd pqscan
go test ./...
CGO_ENABLED=0 GOOS=windows GOARCH=amd64 go build -trimpath -ldflags="-s -w" -o pqscan.exe ./cmd/pqscan
```

Dependencies: `github.com/miekg/dns` v1.1.74 (DNS queries that show the CNAME chain) and `golang.org/x/sys` v0.50.0 (to read Windows DNS settings). Everything else is the Go standard library. The embedded root store is `internal/probe/cacert.pem`. To update it, replace that file with a newer copy from https://curl.se/ca/cacert.pem, check it against the published `.sha256`, then rebuild and record the new version.
