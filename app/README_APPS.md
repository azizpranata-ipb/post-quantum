# pqscan 1.1.0: mobile app API hosts (Addendum 1)

This folder holds the **app part** of the study. It is kept apart from the website study in `..\dist\`, so every file here concerns app API hosts and every file in `dist\` concerns websites. The website files are only read from here and never written.

The same `pqscan.exe` (version 1.1.0) is used. Menus 1–3 work exactly as in version 1.0.5. The website `results.csv` columns are unchanged, and a unit test pins them to the 1.0.5 header. The app work uses two new menu options:

```
  4) Analyse app captures -> reads app_captures\*.pcap, writes app_*.csv
  5) Scan app hosts       -> probes the hosts seen in the captures
  6) Exit
```

For each app, three things are recorded side by side:

| Layer | Question | Source |
|---|---|---|
| **Observed** | What did the app actually negotiate? | The PCAPdroid capture (ClientHello and ServerHello, read passively) |
| **Capability** | Could the same server have negotiated PQ? | Menu 5: Probe A and Probe B on the exact host and port |
| **Website** | What does the organisation's website do? | The website study (`..\dist\results_final.csv`) or `app_paired_websites.csv` |

> **Public repository note.** Of the outputs listed below, only an aggregate per sector (`app_summary_by_sector.csv`) is published here. The per-app files and the captures stay with the researcher, following the ethics rules in section 2.1.

---

## 1. Folder contents

| File | Made by | Content |
|---|---|---|
| `pqscan.exe`, `config.json`, `data\` | setup | `config.json` is the website config plus `website_results_file` and `app_third_party_patterns`. `data\` holds the IP-to-ASN files. |
| `app_captures\` | you | One capture file per app session (see 2.3) |
| `apps.csv` | menu 4 creates the template; you fill it in | One row per app (see 3) |
| `app_connections.csv` | menu 4 | One row per TLS connection in the captures |
| `app_hosts.csv` | menu 4 and 5 | One row per app and host, with the active-scan result once menu 5 has run |
| `app_summary.csv` | menu 4 and 5 | One row per app: observed, capability and website |
| `app_results.csv` | menu 5 | Full probe rows for app hosts. These are the website `results.csv` columns, preceded by `host_type`, `app_slug`, `port` and `cert_requested_A`. |
| `app_paired_websites.csv` | menu 5 | Probe rows for paired websites that are **not** in the website study. Website rules apply (port 443, www fallback). |
| `app_metadata.json` | menu 4 and 5 | Capture files with SHA-256, link types, counts, definitions, the third-party list, and the scan sessions |
| `pqscan_log.txt` | all | Time-stamped log |

---

## 2. Making a capture with PCAPdroid (Android)

### 2.1 Rules (ethics)

- Use only **your own accounts** and a phone you control. Never capture other people's traffic.
- No certificate-pinning bypass, no TLS decryption, no APK decompiling, no root required.
- Keep PCAPdroid's **TLS decryption off**. pqscan reads only the cleartext handshake messages, which are visible without decryption.
- Capture files stay on the researcher's machine. Do not upload them or share them. pqscan never writes packet payloads or application data into any output file, only handshake metadata (names, groups, versions, cipher suite).
- Report results **aggregated per sector**.

### 2.2 Steps

1. Install **PCAPdroid** (by emanuele-f, from Google Play or F-Droid). It is a local VPN app and needs no root.
2. In Android settings, turn **Private DNS off** (Settings → Network → Private DNS → Off). If it stays on, DNS goes out encrypted (DoT), and hosts reached without SNI cannot be named.
3. In PCAPdroid, open Settings:
   - Dump mode: **PCAP file**.
   - **TLS decryption: off.**
   - Optional: under **Target apps**, select only the app you are measuring. This keeps other apps' traffic out of the file.
4. Force-stop the app you will measure (Settings → Apps → app → Force stop). A fresh start makes it open new TLS connections instead of reusing old ones.
5. Press **Start** in PCAPdroid and accept the VPN prompt.
6. Open the app. Log in with your own account and use the main functions for 2–3 minutes (for example search a schedule, open the account page). Do not make payments or transactions.
7. Press **Stop** in PCAPdroid and save the `.pcap` file.
8. Copy it to the PC and rename it:

   ```
   <sector>_<app-slug>_<YYYY-MM-DD>.pcap      e.g.  transportasi_kai-access_2026-12-09.pcap
   ```

   - `sector`: letters only.
   - `app-slug`: lowercase letters, digits and `-`.
   - The date is the capture date.

   `.pcapng` and `.cap` are also accepted. If a name does not follow this pattern, the file is still analysed, and it appears with `name_parse_ok = false` in `app_metadata.json`.
9. Put the file in `app_captures\`. Several files per app (several sessions) are combined by `app-slug`.

### 2.3 Accepted formats

pcap (microsecond or nanosecond, either byte order) and pcapng. Accepted link types: Raw IP (101, which PCAPdroid uses), Ethernet (with VLAN tags), Linux cooked (SLL, SLL2), BSD loopback, and IPv4 or IPv6 raw. IPv4 and IPv6 are both read.

---

## 3. apps.csv (one row per app)

| Column | Meaning |
|---|---|
| `app_slug` | Must equal the slug in the capture file name |
| `app_name`, `package_name` | For example `KAI Access`, plus the package name shown in the Play Store URL (`?id=...`) |
| `sector` | The sector label used in the paper. This overrides the file name. |
| `organization` | The organisation that runs the app |
| `first_party_domains` | The organisation's registrable domains, separated by spaces, `+`, `,` or `;`. Example: `kai.id`. A host is first-party if it equals one of these domains or is a subdomain of one. |
| `paired_website_domain` | The organisation's website, for example `kai.id`. It is looked up in the website study. |
| `selection_reason`, `play_store_downloads`, `selected_on` | Why the app was chosen, the download count, and the date |
| `device_model`, `android_version` | The phone used for the capture |
| `notes` | Free text |

Apps with captures but no row get `needs_metadata = yes`. All of their hosts are then `needs_review`.

---

## 4. How hosts are classified

| `host_class` | Rule |
|---|---|
| `first_party` | Matches `first_party_domains` of the app |
| `third_party` | Matches `app_third_party_patterns` in `config.json` (Google/Firebase, Meta, analytics and attribution SDKs, crash reporting, ads, phone vendors, chat/support, maps, security SDKs). Generic CDN host names are not on this list on purpose. |
| `needs_review` | Neither of the above. Check these by hand: either add the domain to `first_party_domains` or add a pattern to `app_third_party_patterns`, then run menu 4 again. |
| `dns_only` | Resolved by the phone but never connected to (no TCP/TLS and no QUIC) in any capture of that app. These are not scanned. On Android many of them are background look-ups by other components, such as connectivity checks. |

**Host name of a connection.** The host name comes from the SNI. If there is no SNI, it is the most recent DNS answer for that IP address (CNAME chains are followed back to the name that was asked for). Otherwise it is the IP address (`host_from = sni | dns | ip`). Bare IP hosts are listed but not probed.

---

## 5. Menu 4: Analyse app captures (offline, sends nothing)

For each capture, the analysis:

- **Reassembles TCP** per direction: ordered by sequence number, with duplicates removed, stopping at the first gap, and capped at 32 KB per direction.
- **ClientHello**: SNI, supported_groups, key_share groups, supported_versions and ALPN. GREASE values are removed.
- **ServerHello**: version (supported_versions for TLS 1.3), cipher suite and the selected group:
  - TLS 1.3: the key_share.
  - After a HelloRetryRequest: the group of the second ServerHello, with `hrr = yes`.
  - TLS 1.2: the named curve in the ServerKeyExchange.
  - TLS 1.3 resumption without key_share: recorded as PSK-only.
- **Group names**: `0x11EC` X25519MLKEM768, `0x11EB` SecP256r1MLKEM768, `0x11ED` SecP384r1MLKEM1024. `0x6399` and `0x636D` are labelled *obsolete draft* (pre-standard Kyber). Unknown codes are written as hex.
- **DNS** over UDP and TCP: queries and A/AAAA answers.
- **QUIC** (UDP to port 443): only flagged (`quic_seen`). QUIC handshakes are encrypted at the packet level and are not analysed.
- **Plain TCP flows**: counted (`non_tls_tcp_flows`). Their content is not stored.

Run menu 4 again whenever you add captures or edit `apps.csv`. It rewrites all outputs and keeps existing scan results.

---

## 6. Menu 5: Scan app hosts (active, TLS handshakes only)

- **Targets.** Every unique host and port seen in the captures (first-party, third-party and needs-review). DNS-only hosts and bare IPs are skipped.
- **Probes.** The same Probe A and Probe B as the website scan, with the same timeouts, pacing, worker limits and exclusions. Differences from the website scan:
  - the **exact host name** is used, with **no www fallback**;
  - the **port seen in the capture** is used (the most-used port if there were several).
- **Client certificate request.** If the server asks for a client certificate, the status is `mtls_required`:
  - The probe answers with an empty certificate, which is exactly what any client without a certificate sends.
  - In TLS 1.3 the key-exchange group is still recorded, because it is chosen in the ServerHello.
  - A client cannot tell an optional request from a required one.
- **Paired websites.** A paired website that is not in the website study is probed with the website rules and written to `app_paired_websites.csv`.
- **Resume.** Finished rows are kept. Ctrl+C is safe, and running menu 5 again continues where it stopped.

---

## 7. Key columns

**app_connections.csv**

| Column | Meaning |
|---|---|
| `client_offered_groups`, `client_keyshare_groups` | The groups the app offered, and those it sent key shares for |
| `client_offered_pq` | `yes` if the app offered a PQ group |
| `server_selected_group`, `observed_pq` | The group that was negotiated, and whether it is a PQ group |
| `hrr` | `yes` if a HelloRetryRequest happened |
| `server_hello_seen` | `no` if the capture has no ServerHello (connection cut or capture incomplete) |

**app_hosts.csv**

| Column | Meaning |
|---|---|
| `observed_pq_any`, `observed_pq_all` | Whether any or all observed connections to the host negotiated PQ |
| `server_pq_A`, `server_kex_group_A`, `server_pq_supported_B` | Active-scan result |
| `cert_requested_A` | `yes` if the server asked for a client certificate |
| `active_scan_status` | Scan status, `not_scanned_dns_only`, or empty if menu 5 has not run yet |

**app_summary.csv**

| Column | Meaning |
|---|---|
| `observed_pq_first_party` | Share of first-party hosts whose observed connections were PQ: `all`, `partial` or `none` |
| `server_capable_first_party` | Share of first-party hosts with Probe B = yes (`all`, `partial`, `none`). `n/a` before menu 5. |
| `client_offers_pq` | Whether the app offered a PQ group to its first-party hosts (`yes`, `no`, `mixed`) |
| `client_offers_pq_any_host` | The same, over all hosts, including SDKs that use their own TLS stack |
| `gap_server_ready_app_classical`, `gap_hosts` | `yes` if at least one first-party host supports PQ (Probe B = yes) while none of the app's observed connections to it used PQ. In that case the app, not the server, is the limit. |
| `website_pq_A`, `website_pq_supported_B`, `website_source` | The paired website's result |

The analysis is descriptive. No statistical tests between sectors are made for the app part.

---

## 8. Self test

Menu 3 runs the website reference checks. When `app_captures\transportasi_kai-access_2026-12-09.pcap` is present, it also runs the **pilot capture check** and prints PASS or FAIL for each item (22 checks). The expected values are:

- 16 TLS connections with a ServerHello.
- Every ClientHello offers X25519, P-256 and P-384, with an X25519 key share only, and no PQ offer.
- Every connection is TLS 1.3 with X25519.
- These SNIs are present:
  - first-party: api.kai.id, midsvc-rts40.kai.id, midsvcext-rts40.kai.id, memsvcs-rts40.kai.id, emailnotif.kai.id;
  - third-party: id.ironskyapi.seciron.com, sdk-06.moengage.com, firebaselogging-pa.googleapis.com, firebaseremoteconfig.googleapis.com.
- shopee.sg, tokopedia.com, lazada.com, www.bbc.com, www.netflix.com and kompas.com are DNS-only.
- No QUIC.

All 22 passed on 2026-12-09.

---

## 9. Limitations (app part)

- **What is observed.** Only the connections the app made during the captured session are observed. Other features, background jobs and other app versions may use other hosts.
- **Device dependence.** The ClientHello reflects the TLS stack of this phone and Android version: Conscrypt/BoringSSL in the OS, or a library bundled in the app (OkHttp/Cronet). Another device or OS version may offer different groups. Record `device_model` and `android_version` for each app.
- **Session reuse.** Connections that resumed an earlier session (PSK) may show no key-exchange group. Force-stopping the app before each capture reduces this.
- **QUIC.** HTTP/3 traffic is only flagged, never analysed. The active scan of those hosts uses TCP only.
- **VPN capture.** PCAPdroid captures inside the phone, before the network, so what it records is exactly what the app sent. Traffic that bypasses the VPN (rare, e.g. some system services) is not seen.
- **No SNI.** A host reached without SNI is named from DNS seen in the same capture. If Private DNS was on, or the name was cached before the capture started, only the IP address is known.
- **Vantage point.** The active scan has the same single vantage point as the website study. CDN-fronted API hosts show the CDN edge, not the origin.
- **Classification.** `third_party` follows a fixed pattern list. `needs_review` hosts must be resolved by hand before reporting.
