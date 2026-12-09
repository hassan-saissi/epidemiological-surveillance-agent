#!/usr/bin/env python3
"""Search the HDX (CKAN) catalogue for infectious-disease case datasets and
write hdx_inventory.md. Standard library only. No token needed for public data.

Usage: python3 hdx_inventory.py [--out DIR] [--rows N]
"""
import argparse, json, urllib.parse, urllib.request

BASE = "https://data.humdata.org/api/3/action"
QUERIES = ["cholera", "measles", "malaria", "dengue", "ebola", "mpox", "meningitis",
           "yellow fever", "diphtheria", "polio", "epidemiological weekly cases",
           "outbreak cases", "acute watery diarrhoea", "tuberculosis", "HIV"]


def get(path, **params):
    url = f"{BASE}/{path}?{urllib.parse.urlencode(params)}"
    with urllib.request.urlopen(url, timeout=120) as r:
        return json.load(r)["result"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=".")
    ap.add_argument("--rows", type=int, default=25)
    a = ap.parse_args()

    found = {}
    for q in QUERIES:                                   # explore the catalogue
        res = get("package_search", q=q, rows=a.rows, sort="metadata_modified desc")
        for p in res["results"]:
            found.setdefault(p["name"], p)
    json.dump(list(found.values()), open(f"{a.out}/hdx_datasets_raw.json", "w"), indent=1)

    lines = ["# HDX dataset inventory (infectious diseases)", "",
             f"{len(found)} unique datasets from {len(QUERIES)} queries.", "",
             "| Dataset | Org | Period | Update freq | Formats | Link |", "|---|---|---|---|---|---|"]
    for p in sorted(found.values(), key=lambda x: x["title"]):
        fmts = sorted({r.get("format", "") for r in p.get("resources", []) if r.get("format")})
        lines.append(f"| {p['title']} | {(p.get('organization') or {}).get('title', '')} | "
                     f"{p.get('dataset_date', '')} | {p.get('data_update_frequency', '')} | "
                     f"{', '.join(fmts)} | https://data.humdata.org/dataset/{p['name']} |")
    open(f"{a.out}/hdx_inventory.md", "w").write("\n".join(lines) + "\n")
    print(f"wrote {len(found)} datasets")


if __name__ == "__main__":
    main()
