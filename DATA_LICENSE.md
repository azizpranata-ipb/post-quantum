# Data licence: CC BY 4.0

The measurement data in this repository is licensed under the **Creative Commons Attribution 4.0 International** licence (CC BY 4.0): https://creativecommons.org/licenses/by/4.0/

The data covered:

- every `.csv` and `.json` file in `web/` and `app/`, excluding `config.json`;
- `web/seeds/`, `web/1_discovery/`, `web/2_study_list/`, `web/3_main_scan/` and `web/4_retry/`;
- the scan logs.

You may share and adapt the data for any purpose, including commercial use. You must give appropriate credit: cite the accompanying paper, or this repository until the paper is published. You must also indicate whether you made changes.

**Software** (the Go source in `source/`, the scripts in `web/scripts/`, the `pqscan.exe` binaries and the `config.json` files) is licensed under the MIT License; see `LICENSE`.

## Third-party data included

These files keep their original terms:

| File | Source | Terms |
|---|---|---|
| `web/data/tranco_GQ5JK.csv.zip` | Tranco list (https://tranco-list.eu, list ID GQ5JK) | See the Tranco website |
| `web/data/ip2asn-*.tsv.gz`, `app/data/ip2asn-*.tsv.gz` | iptoasn.com | Public Domain Dedication and License (PDDL) |
| `web/data/ct_names_collected.txt` | Certificate Transparency logs, queried through crt.sh | Public CT log data |
