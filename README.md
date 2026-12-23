# Tees Valley Local Evidence

Open data behind RCVDA's **Local Evidence Dashboard** — the local evidence a voluntary or community group needs to quote in a funding bid, for each of the five Tees Valley authorities (and Tees Valley as a whole), with England benchmarks where available.

## Measures (v1)

| Measure | Lowest level | Source | Data year |
|---|---|---|---|
| Deprivation (IMD 2025, % of LSOAs in deciles 1–3) | LSOA → borough → Tees Valley | MHCLG, English Indices of Deprivation 2025 | 2025 |
| Business density (active enterprises per 10,000 people) | Borough | ONS Business Demography 2025 | 2025 |
| Start-ups per head (business births per 10,000 people) | Borough | ONS Business Demography 2025 | 2025 |
| VCSE density (active based-in orgs per 10,000 people) | Borough | RCVDA State of the Sector | live feed |

Denominator throughout: ONS mid-2025 population estimates (Nomis).

## Build

`build_local_evidence.py` rebuilds every figure from the open sources and writes `data/local-evidence-dashboard-data.json` (areas, measures, numerator/denominator and a ready copy-sentence per figure) and `data/local-evidence-dashboard-tidy.csv` (tidy long).

```
python3 build_local_evidence.py --store "<ONS/MHCLG data store root>" --vcse "<tees-valley-vcse-aggregates.json>" --out data
```

Validation: the deprivation figures reproduce MHCLG's published IoD2025 LSOA deciles exactly; the Business Demography reader is cross-checked against the prior-year per-10k figures.

## Notes and caveats

- Business counts are control-rounded to base 5 (ONS).
- Business density and start-ups exist at **borough** level only (ONS publishes Business Demography at local-authority level).
- Deprivation percentages count **places (LSOAs), not people**.
- VCSE density has **no England benchmark** in v1 (the State of the Sector feed is Tees Valley only); a like-for-like national benchmark is planned.
- Start-ups are reported **per head**; as a share of existing businesses the picture differs.

## Licence

Code: MIT. Data: CC BY-NC-SA 4.0 © RCVDA; underlying register, business and deprivation data under the Open Government Licence v3.0.
