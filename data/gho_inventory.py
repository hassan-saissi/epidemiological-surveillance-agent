#!/usr/bin/env python3
"""Explore the WHO GHO OData API and write dataset_inventory.md.

Steps: (1) download the indicator catalogue, (2) keep infectious-disease
indicators by keyword, (3) profile geographic/temporal/other dimensions,
(4) save a sample API response per indicator, (5) write the inventory.

Usage: python3 gho_inventory.py [--base URL] [--out DIR] [--max-indicators N]
Standard library only.
"""
import argparse, json, re, sys, urllib.parse, urllib.request
from collections import Counter

KEYWORDS = (r"tubercul|\bTB\b|HIV|AIDS|malaria|measles|rubella|hepatitis|syphilis|"
            r"gonorrh|chlamydia|trichomon|cholera|polio|diphtheria|tetanus|pertussis|"
            r"DTP|BCG|immuniz|vaccin|meningit|pneumococc|rotavirus|HPV|"
            r"leprosy|leishmani|trypanosom|schistosom|filariasis|onchocerc|trachoma|"
            r"yaws|rabies|buruli|dengue|ebola|influenza|COVID|typhoid|"
            r"neglected tropical|helminth|infection|communicable|antimicrobial")


def get(url):
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def get_all(url, limit=None):
    rows = []
    while url:
        page = get(url)
        rows += page.get("value", [])
        if limit and len(rows) >= limit:
            return rows[:limit]
        url = page.get("@odata.nextLink")
    return rows


def profile(rows):
    sp = Counter(r.get("SpatialDimType") for r in rows)
    years = [r["TimeDim"] for r in rows if isinstance(r.get("TimeDim"), int)]
    p = {
        "rows": len(rows),
        "spatial_types": dict(sp),
        "countries": len({r["SpatialDim"] for r in rows if r.get("SpatialDimType") == "COUNTRY"}),
        "time_types": dict(Counter(r.get("TimeDimType") for r in rows)),
        "year_min": min(years) if years else None,
        "year_max": max(years) if years else None,
        "numeric_missing": sum(r.get("NumericValue") is None for r in rows),
        "has_ci": any(r.get("Low") is not None for r in rows),
    }
    for k in ("Dim1", "Dim1Type", "Dim2", "Dim2Type", "Dim3", "Dim3Type"):
        vals = Counter(r.get(k) for r in rows if r.get(k))
        if vals:
            p[k] = dict(vals.most_common(8))
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="https://ghoapi.azureedge.net/api")
    ap.add_argument("--out", default=".")
    ap.add_argument("--max-indicators", type=int, default=60)
    a = ap.parse_args()
    base = a.base.rstrip("/")

    cat = get_all(f"{base}/Indicator")                       # step 1
    json.dump(cat, open(f"{a.out}/indicators_all.json", "w"), indent=1)
    hits = [i for i in cat if re.search(KEYWORDS, i["IndicatorName"], re.I)]  # step 2
    print(f"{len(cat)} indicators, {len(hits)} infectious-disease matches")

    lines = [f"# Dataset inventory (generated from {base})", "",
             f"Catalogue size: {len(cat)} indicators; keyword matches: {len(hits)}", "",
             "| Code | Name | Rows | Spatial types | Countries | Years | Extra dims | CI |",
             "|---|---|---|---|---|---|---|---|"]
    samples = {}
    for ind in hits[: a.max_indicators]:
        code = ind["IndicatorCode"]
        try:
            rows = get_all(f"{base}/{urllib.parse.quote(code)}")  # step 3
        except Exception as e:
            lines.append(f"| {code} | {ind['IndicatorName']} | ERROR {e} | | | | | |")
            continue
        if not rows:
            continue
        samples[code] = rows[:3]                                # step 4
        p = profile(rows)
        extra = ", ".join(k for k in ("Dim1", "Dim2", "Dim3") if k in p)
        lines.append(f"| {code} | {ind['IndicatorName']} | {p['rows']} | "
                     f"{','.join(map(str, p['spatial_types']))} | {p['countries']} | "
                     f"{p['year_min']}-{p['year_max']} | {extra} | {'yes' if p['has_ci'] else 'no'} |")
        print("profiled", code)
    json.dump(samples, open(f"{a.out}/sample_responses.json", "w"), indent=1)
    open(f"{a.out}/dataset_inventory.md", "w").write("\n".join(lines) + "\n")  # step 5


if __name__ == "__main__":
    sys.exit(main())
