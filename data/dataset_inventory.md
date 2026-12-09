# WHO GHO: dataset inventory (infectious diseases)

Compiled 2026-12-09.

**Status: catalogue-level only.** The workspace's network policy blocked `ghoapi.azureedge.net` and `xmart-api-public.who.int` (HTTP 403 on CONNECT), so no live API responses were pulled. Everything below comes from WHO's public GHO web pages. Items marked **TO VERIFY** need a run of `gho_inventory.py` from a machine with open internet. That run replaces this file with measured row counts, years and dimensions.

## 1. API reference (from WHO's GHO OData documentation)

- Base URL in the docs: `https://ghoapi.azureedge.net/api`. One third-party source says this host now returns HTTP 500 and that WHO moved the same indicators to the Data Hub at `https://xmart-api-public.who.int/DATA_/`. The WHO docs page does not confirm this, so **TO VERIFY** which host answers. The script takes `--base`.
- Endpoints:

| Purpose | Path |
|---|---|
| List dimensions | `/api/Dimension/` (keep the trailing slash) |
| Values of a dimension | `/api/DIMENSION/{CODE}/DimensionValues`, e.g. `COUNTRY` |
| Regions | `/api/DIMENSION/REGION` |
| Indicator catalogue | `/api/Indicator` |
| Indicator data | `/api/{IndicatorCode}`, e.g. `/api/WHOSIS_000001` |

- Filter examples from the docs:
  - `$filter=contains(IndicatorName,'Household')`
  - `$filter=Dim1 eq 'MLE'`
  - `$filter=Dim1 ne null` or `Dim1 eq null`
  - `date(TimeDimensionBegin) ge 2011-01-01 and date(TimeDimensionBegin) lt 2012-01-01`
- Record fields seen in public examples (**TO VERIFY** against a live response): `Id`, `IndicatorCode`, `SpatialDimType`, `SpatialDim`, `ParentLocationCode`, `TimeDimType`, `TimeDim`, `Dim1`/`Dim1Type`, `Dim2`, `Dim3`, `Value`, `NumericValue`, `Low`, `High`, `TimeDimensionBegin`/`End`.
- `SpatialDim` holds ISO3 codes for countries and aggregate codes (GLOBAL, WHO regions, income groups) otherwise. Always filter on `SpatialDimType eq 'COUNTRY'` to avoid mixing the two.
- WHO notes that the current OData API is to be replaced by a new implementation with standardized field names, so field names may change.

## 2. Infectious-disease indicator groups (WHO indicator-groups page)

| Domain | Groups |
|---|---|
| HIV | size of the epidemic; ART coverage; paediatric ART; testing and counselling; PMTCT |
| Tuberculosis | incidence; deaths; new case notifications; treatment coverage; treatment success; drug-resistant TB; TB/HIV co-epidemic |
| Malaria | cases; deaths; testing and diagnosis; treatment and intervention coverage |
| Hepatitis | cases and deaths; surface antigen; testing and diagnosis; treatment; B testing/treatment in antenatal care |
| STIs | active syphilis; congenital syphilis; syphilis in pregnancy; chlamydia; gonorrhoea; trichomoniasis; gonococcal AMR (WHO-GASP) |
| Neglected tropical diseases | Buruli ulcer; HAT; leishmaniasis; leprosy; lymphatic filariasis; onchocerciasis; rabies; schistosomiasis; STH; taeniasis/cysticercosis; trachoma; yaws |
| Vaccine-preventable | immunization coverage estimates; vaccine-preventable diseases (reported cases) |
| AMR | antibiotic use; bloodstream infections due to resistant organisms (SDG 3.d.2) |

## 3. Candidate datasets

The indicator-name index page was truncated after section "D". Only A–D entries were visible, so entries E–Z (HIV, TB, malaria, measles, hepatitis, polio, cholera and so on) must come from the API catalogue.

**Seen on the index page (A–D):**

| Indicator name | Domain |
|---|---|
| BCG immunization coverage among 1-year-olds (%) | Immunization |
| Congenital syphilis number of cases, reported | STI |
| Congenital syphilis reported rate per 100 000 live births | STI |
| Congenital Rubella Syndrome, number of reported cases | Vaccine-preventable |
| Buruli ulcer: confirmed cases, number | NTD |
| Buruli ulcer: suspected cases, number | NTD |
| Buruli ulcer: status of endemicity | NTD |
| Bejel, status of endemicity | NTD |
| Acute respiratory infection: care-seeking for children with symptoms (%) | Respiratory |
| AMR WHO-GASP reporting countries | AMR |
| Gonorrhoea antimicrobial resistance: isolates tested and proportion resistant (azithromycin) | AMR/STI |
| Bloodstream infection: E. coli resistant to third-generation cephalosporins (%) | AMR |
| Bloodstream infection: MRSA, proportion (%) | AMR |

Each name has a details page at `https://www.who.int/data/gho/data/indicators/indicator-details/GHO/<slug>`.

**Fields still to fill from a live run:** indicator code, row count, number of countries, year range, extra dimensions (sex, age, etc.), and whether `Low`/`High` are populated. All are **TO VERIFY**.

## 4. Suitability criteria

Mark a dataset suitable when it has:

- `SpatialDimType = COUNTRY` coverage for at least ~100 countries;
- at least 10 distinct years;
- mostly non-null `NumericValue`.

Prefer indicators with `Low`/`High` for uncertainty. Treat endemicity-status and "reporting countries" indicators as categorical, not numeric time series.

## 5. How to complete the inventory

```
python3 gho_inventory.py --out ./gho_out                        # classic host
python3 gho_inventory.py --base <DATA_HUB_ODATA_URL> --out ./gho_out   # if the classic host is down
```

The script writes `indicators_all.json` (full catalogue), `sample_responses.json` (first rows per indicator) and a measured `dataset_inventory.md`.

## Sources

- WHO GHO OData API documentation: https://who.int/data/gho/info/gho-odata-api
- GHO indicator index: https://www.who.int/data/gho/data/indicators/indicators-index
- GHO indicator groups: https://who.int/data/gho/data/themes/topics/indicator-groups
- Third-party note on the host change (unconfirmed by WHO): https://apify.com/logiover/who-gho-scraper
