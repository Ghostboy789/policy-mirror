# Policy Mirror

One US bank's mortgage approve/deny decisions for 2024, rebuilt as six readable rules from public HMDA data, then tested once on the bank's 2025 decisions, with a breakdown of where the rules and the bank disagree by income band and by race.

Site: [policy-mirror-eight.vercel.app](https://policy-mirror-eight.vercel.app)

**Result: PASS.** The six rules agreed with U.S. Bank on 91.86% of its 41,781 in-scope 2025 decisions (95% interval 91.36% to 92.33%, county bootstrap), with Cohen's kappa 0.48 (0.46 to 0.50). The bar, set in [`PLAN.md`](PLAN.md) before the 2025 file was downloaded, was at least 90.0% agreement, the interval's low end at least 89.0%, and kappa's low end at least 0.40.

Read it against the floor: approving everyone scores 89.40%, and a single cut (deny if DTI is 50% or more) scores 91.77%. The policy is close to two lines: deny if DTI is 50% or more or income is $28k or less. Among applicants those rules would approve, the bank denied 16.82% of Black applicants against 5.88% of White applicants, and 11.88% of low-income applicants against 5.06% of upper-income ones. The bank's own reasons for those denials are mostly collateral, credit history and unverifiable information, which public HMDA does not record. So the gaps show where a fair-lending review would look first. They are not a finding of discrimination. Details: [`docs/FINDINGS.md`](docs/FINDINGS.md), [`artefacts/holdout_result.json`](artefacts/holdout_result.json), [`artefacts/fairness.json`](artefacts/fairness.json).

## Data

Public HMDA loan/application register from the FFIEC / CFPB Data Browser API, no sign-in: U.S. Bank National Association (LEI `6BYL5QZYBDK8S7L73M02`), 2024 and 2025, files hashed in [`config/manifest.csv`](config/manifest.csv). In scope: closed-end, first-lien, owner-occupied, site-built 1 to 4 unit home purchase and refinance applications that the bank approved or denied. The raw CSVs stay outside the repo; only aggregates are committed.

## Rebuild

```bash
make env          # Python 3.12 venv with pinned packages
make fetch        # two CSVs, about 50 MB each
make scope power  # scope funnel, blank rates, power check (2024 only)
make freeze       # six rules and baselines on 2024; refuses if already frozen
make test-open    # once: writes artefacts/holdout_result.json
make fairness     # deviations by income band and race, both years
make site check   # static site in site/, ruff and tests
```

Data goes to `../policy-mirror-internal` by default; set `DATA=` to change it. `make site` and `make check` need no data.

## Layout

| Path | What it does |
|---|---|
| `policymirror/fetch.py` | downloads one lender-year from the Data Browser API, SHA-256 manifest |
| `policymirror/data.py` | scope funnel, the twelve pre-decision features, income bands, race groups, sealed outcomes |
| `policymirror/fit.py` | power check, the six-leaf tree in words, baselines, the freeze |
| `policymirror/evaluate.py` | the one-time test, intervals, pass rule, deviations and fairness tables |
| `policymirror/stats.py` | Wilson, Newcombe, Cohen's kappa, county-cluster bootstrap |
| `policymirror/render.py` | the static site, built from `artefacts/` |

## Limits

HMDA has no repayment outcome, so this shows what the policy looks like, not whether it is a good one. There is no credit score, assets or appraisal detail. One bank, one product scope, two years. The lender was picked on 2024 fits so that the test could go either way; PLAN.md section 2 shows how.
