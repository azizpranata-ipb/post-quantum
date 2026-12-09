# Post-quantum TLS readiness of Indonesian critical-sector services

Data and tooling for a measurement study of **hybrid post-quantum key exchange (X25519MLKEM768)** in TLS. The study covers organisations in the critical sectors of Perpres 82/2022 (Infrastruktur Informasi Vital) in Indonesia. It has two parts:

- **Websites.** 3,417 hosts of 2,621 organisations. 2,121 organisations are in critical sectors, including 700 in government; 500 education organisations form a comparison group. Measured on 2026-12-09 with `pqscan` 1.0.5.
- **Mobile-app API hosts (supplementary).** 12 official non-banking apps. Each app's passive on-device capture is compared with an active probe of the same servers and with the organisation's website. Measured on 2026-12-09 with `pqscan` 1.1.0.

The measurement is **TLS handshakes plus DNS only**. No HTTP requests and no application data were sent.

## Background and motivation

### Encrypted traffic can be recorded now and decrypted later

Almost every HTTPS connection today agrees on its session keys with elliptic-curve Diffie–Hellman (X25519 or P-256). A large enough quantum computer running Shor's algorithm would break these schemes. Nobody can say when such a machine will exist, but the risk has already started. An attacker can **record encrypted traffic today and decrypt it once quantum computers are available** ("harvest now, decrypt later"). Data that must stay confidential for years is exposed now if its key exchange is classical: identity numbers, health records, tax and social-security data, government communication.

Certificates and signatures can be replaced at the moment a quantum computer appears. Key exchange cannot: traffic recorded today stays decryptable. **Key exchange is therefore the first part of TLS that has to migrate**, and it is the part this study measures.

### The standards and the browsers are ready

- In August 2024, NIST published **FIPS 203 (ML-KEM)**, the standardised form of CRYSTALS-Kyber.
- The IETF defined **hybrid** TLS 1.3 key-exchange groups that combine ML-KEM with a classical curve. The connection then stays secure as long as either part is unbroken. The most widely used is **X25519MLKEM768** (code point `0x11EC`).
- Chrome, Edge and Firefox offer X25519MLKEM768 by default, and large CDNs such as Cloudflare accept it.
- NIST's transition guidance (IR 8547, draft) plans to deprecate classical public-key algorithms after 2030 and to disallow them after 2035.

When a browser offers PQ key exchange, whether it is used depends entirely on the **server operator**: their TLS library, configuration, and the CDN or hosting provider in front of the service. Adoption is therefore uneven, and it can be measured from outside.

### Why Indonesia, and why the critical sectors

- **Perpres 82/2022 on the protection of vital information infrastructure** (Pelindungan Infrastruktur Informasi Vital) names the sectors whose disruption would affect the public, the economy or national security: government administration, energy and mineral resources, transportation, finance, health, information and communication technology, food, and defence. The confidential data these sectors handle is the data most exposed to "harvest now, decrypt later".
- **Government services are frequent targets.** The ransomware attack on the Temporary National Data Centre (PDNS) in June 2024 disrupted many public services, which shows how much depends on these systems.
- **Little is known about Indonesia.** Published measurements of PQ adoption mostly describe global top-site lists or Western countries. There is no published baseline for Indonesian public-sector and critical-sector services, many of which run their own servers or local hosting instead of a large CDN.

### Why mobile apps as well

Many Indonesians reach public services through official **mobile apps** rather than websites: health insurance, social security, transport tickets, fuel subsidies, telecom accounts. An app's traffic goes to API servers that can differ from the website's servers, and the app uses its own TLS stack, not the browser's. A PQ-ready website therefore says little about the app. The supplementary app study measures three things side by side:
- what the app actually negotiates;
- what its servers could negotiate;
- what the organisation's website does.

### Research questions

1. **RQ1. Adoption.** What share of Indonesian critical-sector organisations negotiates hybrid PQ key exchange with a current browser-like client, and how does this differ between sectors and from the education comparison group?
2. **RQ2. Drivers.** How far is adoption explained by hosting: CDN fronting versus self-hosting? What do the servers that do not adopt PQ have in common (TLS version, offered groups, hosting network)?
3. **RQ3. Apps.** Do the official apps of these organisations use PQ key exchange? If they don't, is the limit on the server side or in the app's own TLS client?

The aim is a **dated, reproducible baseline** (9 December 2026) that later measurements can be compared against. It should also give operators and regulators concrete evidence of where migration stands.

## Repository layout

| Folder | Content |
|---|---|
| `web/` | Website study: tool, configuration, the study list, discovery, main scan, retry and the final dataset |
| `app/` | Mobile-app API host study: tool, configuration, method and **results aggregated per sector** |
| `source/` | Source code of `pqscan` 1.0.5 and 1.1.0, with build information and hashes |

### Main datasets

| File | Description |
|---|---|
| `web/results_final.csv` | **Website dataset.** One row per host: the main scan merged with one retry of problem hosts. The merge rules are in `web/results_final_merge.json`, and the columns `source_scan`, `main_status` and `retry_status` show which scan each row comes from. |
| `web/2_study_list/study_list.csv` | Organisation, sector and role (main site or subdomain) of every host |
| `app/app_summary_by_sector.csv` | App study aggregated per sector. *Observed*: what the apps negotiated. *Capability*: what their servers support (Probe B). *Website*: the paired websites' results. App names, host names and IP addresses are not published (see Ethics). |

Column definitions and the full method are in `web/README.md` (websites) and `app/README_APPS.md` (apps).

## Method in brief

- **Discovery** used the Tranco list, Certificate Transparency (crt.sh), and curated seed lists from official registers (`web/seeds/`).
- **Study list.** `web/scripts/select_study.py` draws the study list with a fixed random seed (20261209). The unit of analysis is the organisation: its main site plus at most two subdomains.
- **Two TLS probes per host.**
  - **Probe A** is browser-like: TLS 1.2–1.3, groups X25519MLKEM768, X25519, P-256 and P-384.
  - **Probe B** offers TLS 1.3 with X25519MLKEM768 as the only group, which shows whether the server supports PQ.
- **Vantage point:** one location in Jakarta, ISP PT Telio Inti Nusa (AS138828). Its IP address is not published.
- **Apps.** Traffic was captured on-device with PCAPdroid on the researcher's own accounts, with TLS decryption off. Only handshake metadata (server names, offered and selected groups, versions) was extracted.

## Ethics and data handling

- Handshake-only scanning, with rate limits enforced in code: at most 10 parallel workers here, and at least 200 ms between connections per worker.
- Military (`.mil.id`), intelligence and state-cipher agency domains were excluded.
- **App results are published per sector only.** The per-app, per-host and per-connection files, and the packet captures, stay with the researcher. The captures contain the researcher's own traffic. The researcher keeps a SHA-256 hash of every capture for verification. The one exception is the pilot app used to validate the tool (KAI Access): its expected values are part of the tool's self test (`app/README_APPS.md`, section 8).
- The scanning IP address is redacted in configuration, metadata and log files.
- No TLS decryption, no certificate-pinning bypass, no APK analysis.
- The absence of post-quantum key exchange is not a vulnerability that can be exploited today. The data describe the state of adoption on the measurement date.

## Reproducing

The tools are static Windows executables (`web/pqscan.exe` 1.0.5 and `app/pqscan.exe` 1.1.0). To rebuild from source with Go 1.27.4:

```
go test ./...
CGO_ENABLED=0 GOOS=windows GOARCH=amd64 go build -trimpath -ldflags="-s -w" -o pqscan.exe ./cmd/pqscan
```

The expected hashes are in `source/BUILD_INFO_v1.0.5.txt` and `source/BUILD_INFO_v1.1.0.txt`. A new scan gives a new snapshot, not the same values: servers change over time.

## Fingerprints of the key files (SHA-256)

| File | SHA-256 |
|---|---|
| `web/pqscan.exe` | `ab745319a02d27534aa9610c46a9effb867432c84d8a3fb48f1570ecd948c94d` |
| `app/pqscan.exe` | `1931f5d3622447cda097d5bfbd93fb411053acd6a1605b0595c09ee307a60201` |

## Licence

- **Code** (`source/`, `web/scripts/`, the `pqscan.exe` binaries and `config.json`): MIT License, see `LICENSE`.
- **Data** (the measurement CSV/JSON files and logs): CC BY 4.0, see `DATA_LICENSE.md`. Please cite the accompanying paper when you use the data.
- Third-party datasets included (Tranco, iptoasn.com, CT names) keep their own terms; they are listed in `DATA_LICENSE.md`.
