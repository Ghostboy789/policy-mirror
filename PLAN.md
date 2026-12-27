# Policy Mirror: pre-registered plan

Written and committed on 25 Dec 2026, before any 2025 file was downloaded. Only 2024 data has been read. Every number here is also in `config/frozen.yaml`, and a test checks that the two agree. After this commit a number may change only by a dated amendment at the end of this file, made before `artefacts/frozen.json` exists, and approved by Medhansh.

## 1. Question

Can one US bank's mortgage approve/deny decisions for 2024 be written down as **six readable rules**, and do those rules still agree with the bank's own decisions in 2025? Where they disagree, who is on the other side of the disagreement, by income band and by race?

HMDA records no repayment outcome, so this project says what the policy looks like from outside, not whether it is a good policy. Public HMDA has no credit score, so any rule set built from it will miss decisions driven by credit history. That gap is part of the finding, not a defect to hide.

## 2. Data

FFIEC / CFPB HMDA Data Browser API, public loan/application register, no sign-in:

`https://ffiec.cfpb.gov/v2/data-browser-api/view/csv?years=YYYY&leis=LEI&actions_taken=1,2,3`

The API answers with a redirect to a static CSV on `files.ffiec.cfpb.gov`. Checked live on 25 Dec 2026: filer lists exist for 2018 to 2025; the CSV has 99 columns, among them `action_taken`, `denial_reason-1` to `-4`, `income`, `derived_race`, `derived_ethnicity`, the `applicant_race-*` and `applicant_ethnicity-*` fields, `loan_amount`, `debt_to_income_ratio` and `loan_to_value_ratio` (combined LTV). The 2024 file for the chosen lender is 49.6 MB with 130,482 rows. Every raw file is hashed (SHA-256) in `config/manifest.csv`. Raw files stay outside the repo in `../policy-mirror-internal/`. Only aggregates are committed.

**Lender: U.S. Bank National Association, LEI 6BYL5QZYBDK8S7L73M02.**

How it was chosen, on 2024 data only. Fourteen large depository filers from the 2024 filer list were scouted. For each, a 6-leaf tree was fitted with 5-fold cross-validation on the in-scope 2024 rows (section 3), using roughly the feature list in section 5:

| Lender | In-scope 2024 decisions | Approve-everyone | 6-leaf tree, CV agreement | CV kappa |
|---|---|---|---|---|
| JPMorgan Chase | 78,718 | 88.0% | 92.4% | 0.56 |
| Navy Federal CU | 45,972 | 77.6% | 86.5% | 0.53 |
| U.S. Bank | 45,178 | 87.0% | 90.7% | 0.46 |
| Wells Fargo | 42,744 | 72.2% | 87.0% | 0.64 |
| Discover Bank | 31,326 | 74.2% | 91.3% | 0.79 |
| Bank of America | 30,409 | 86.7% | 90.4% | 0.45 |
| Flagstar | 30,478 | 72.7% | 77.7% | 0.29 |
| Huntington | 21,203 | 88.2% | 92.1% | 0.50 |
| Truist | 15,978 | 88.0% | 91.6% | 0.46 |
| Regions | 15,660 | 76.6% | 84.5% | 0.49 |
| Fifth Third | 13,861 | 83.2% | 89.5% | 0.55 |
| PNC | 13,372 | 85.5% | 89.4% | 0.39 |
| Citizens | 11,558 | 81.8% | 87.2% | 0.48 |
| Coastal Community | too few in scope | | | |

The rule for the pick: at least 40,000 in-scope decisions, a filer count that did not move by more than 25% from 2024 to 2025 (the count of all records, read from the public filer list, which holds no outcomes), and a test that can go either way. Chase more than doubled its records in 2025 (150,113 to 368,994), so its 2025 book is a different mix. Navy Federal and Wells Fargo cannot reach 90% even with an unrestricted boosted model on 2024 (89.0% and 88.2%), so a test on them could not pass. Discover's records fell from 216,146 to 68,974 after its sale, and it is below 40,000 anyway. U.S. Bank is left: 202,480 records in 2024 and 197,651 in 2025, with 2024 cross-validated agreement of 90.7%, right at the bar.

This choice used 2024 fits, so the plan says so plainly: the lender was picked so that the test is a fair coin-flip, not so that it passes. The test is out of time, and no 2025 row has been read.

## 3. Unit, scope and outcome

The unit is **one application with a credit decision**: `action_taken` is 1 (originated), 2 (approved, not accepted) or 3 (denied). Withdrawn (4), incomplete (5), purchased loans (6) and preapproval records (7, 8) are left out.

In scope, all of these must hold:

- closed-end (`open-end_line_of_credit` = 2), not for business (`business_or_commercial_purpose` = 2), not reverse (`reverse_mortgage` = 2);
- first lien (`lien_status` = 1), principal residence (`occupancy_type` = 1), site-built (`construction_method` = 1), 1 to 4 units;
- purpose home purchase (1), refinance (31) or cash-out refinance (32).

**Outcome:** deny = 1 if `action_taken` = 3, else 0. Approved means 1 or 2.

## 4. Years

| Set | Year | Use |
|---|---|---|
| Train | 2024 | fit the rules and every baseline; power check |
| **Test** | **2025** | **opened once, after `artefacts/frozen.json` exists** |

HMDA's public file has no action date, so there is no within-year split and no tuning set. The method below has no free settings to tune.

## 5. Features

Only facts the bank had before deciding, and nothing protected or a close proxy for it:

| Feature | From | Note |
|---|---|---|
| dti | `debt_to_income_ratio` | bands mapped to midpoints: <20% → 15, 20%-<30% → 25, 30%-<36% → 33, 50%-60% → 55, >60% → 65; 36 to 49 are exact |
| cltv | `loan_to_value_ratio` | percent |
| income | `income` | $ thousands |
| loan_amount | `loan_amount` | $ |
| property_value | `property_value` | $ |
| loan_to_income | loan_amount ÷ (income × 1,000) | missing if income ≤ 0 |
| loan_term | `loan_term` | months |
| purpose | `loan_purpose` | 1, 31, 32 |
| loan_type | `loan_type` | 1 conventional, 2 FHA, 3 VA, 4 USDA |
| conforming | `conforming_loan_limit` = C | 1 or 0 |
| preapproval | `preapproval` = 1 | requested or not |
| direct | `submission_of_application` = 1 | sent straight to the bank |

Missing or "Exempt" numbers are filled with the 2024 median, so a rule can never key on a field being blank. How often a field is blank is reported by outcome.

**Never used as features:** race, ethnicity, sex, age, any geography (state, county, tract, MSA) and the tract demographic fields; AUS type (a denied file is often never run through one); denial reasons; and every field that exists only after a decision: `interest_rate`, `rate_spread`, `hoepa_status`, `total_loan_costs`, `total_points_and_fees`, `origination_charges`, `discount_points`, `lender_credits`, `purchaser_type`, `prepayment_penalty_term`, `intro_rate_period`. A test fails the build if the feature code names any of them.

## 6. Rule method

A **decision tree with at most 6 leaves**; each leaf is one rule. scikit-learn `DecisionTreeClassifier` with `max_leaf_nodes` = 6, `min_samples_leaf` = 1% of train rows (rounded up), criterion gini, `random_state` 2024, no class weights. It is fitted once on all in-scope 2024 rows. A leaf says deny when its 2024 deny share is above 0.5.

Each rule is printed in words with its thresholds, its 2024 row count and deny share. The split thresholds are kept exactly as fitted; the words may round them only where the feature is a whole number (for example dti > 45.5 reads "DTI 46% or more").

## 7. Baselines

All fitted on 2024 and scored on 2025, with the same intervals:

1. **Approve everyone.** Agreement equals the approval share.
2. **One rule:** a tree with 2 leaves on the same features (the single best cut).
3. **Unrestricted model:** scikit-learn `HistGradientBoostingClassifier`, library defaults, `random_state` 2024, same features, threshold 0.5. This is the price of readability: how much agreement six rules give up.

After the test, and only as a diagnostic, the same 6-leaf method is refitted on 2025. The gap between that refit and the frozen rules is drift; the gap between the refit and 100% is what six rules cannot say. It is not in the pass rule.

## 8. Pass rule

On all in-scope 2025 applications, with the frozen 2024 rules:

**PASS** if all three hold:

- agreement (share of applications where rules and bank decide the same) is at least **90.0%**;
- the lower end of the **wider** of the two 95% intervals for agreement is at least **89.0%**;
- the lower end of the 95% county-bootstrap interval for **Cohen's kappa** is at least **0.40**.

Anything else is **FAIL**.

Why the kappa leg: U.S. Bank approves 87% of these applications in 2024, so "approve everyone" already scores about 87%. Ninety per cent alone would let a near-empty rule set pass. Kappa measures agreement beyond what the two decision rates give by chance; 0.40 is the usual floor for "moderate" agreement, fixed now.

**Intervals.**

- **Wilson** 95% interval on the agreement share, treating applications as independent.
- **County-cluster bootstrap:** applications in the same county share a housing market and an appraisal climate, so resample counties (state code + county code; blank county is its own cluster) with replacement, 2,000 draws, seed **2024**. Recompute agreement and kappa. Percentile interval, 2.5th to 97.5th.

"Wider" means the larger upper minus lower.

## 9. Power check (before freezing, 2024 only)

1. Split the 2024 in-scope rows into two random halves (seed 2024). Fit the section 6 tree on one half and score the other.
2. Compute the county-bootstrap half-width of agreement and of kappa on the scored half.
3. Scale each by √(scored half rows ÷ expected 2025 rows). The expected 2025 row count is the in-scope count of the 2025 file, counted from scope fields only (`action_taken` is used only as the 1/2/3 filter, never split by value).
4. If the expected agreement half-width is **1.0 points or more**, or the expected kappa half-width is **0.05 or more**, a point estimate at the bar would fail on noise. Medhansh is told and offered a dated amendment.

The result goes to `artefacts/power_check.json` either way.

## 10. Deviations

A **deviation** is an application where the rules and the bank disagree. There are two kinds:

- **Unexplained denial:** the bank denied, the rules approve.
- **Unexplained approval:** the bank approved, the rules deny (an exception, or information the rules cannot see).

Rates are taken within the rules' own decision: unexplained-denial rate = bank denials among rules-approve applications; unexplained-approval rate = bank approvals among rules-deny applications. For unexplained denials, the bank's first denial reason is tabulated (HMDA codes 1 to 10).

## 11. Fairness breakdowns

Reported on 2025, and also on 2024 in-sample for comparison. None of it is in the pass rule.

**Income band**: applicant income × 1,000 ÷ `ffiec_msa_md_median_family_income`. The bands are the usual CRA ones: low under 50%, moderate 50% to under 80%, middle 80% to under 120%, upper 120% or more; unknown if income or area median is missing.

**Race and ethnicity**: Hispanic or Latino if `derived_ethnicity` says so; otherwise non-Hispanic by `derived_race`: White, Black or African American, Asian, Joint, and Other (American Indian or Alaska Native, Native Hawaiian or Other Pacific Islander, 2 or more minority races); plus Not available. Any group under 300 test applications is shown but not flagged.

For each group: applications, bank deny rate, rules deny rate, agreement, unexplained-denial rate and unexplained-approval rate, each with a Wilson interval. The gap in unexplained-denial rate against the reference group (non-Hispanic White; upper income) gets a Newcombe 95% interval. A gap is **flagged** if it is at least **2.0 points** and its interval excludes zero.

How to read a flag: among applicants the six rules would approve, the bank denied this group more often. HMDA has no credit score, assets or employment record, so a flag is a place to look, not a finding of discrimination.

## 12. Leakage guards

1. No 2025 file is downloaded until this plan is committed, and no 2025 `action_taken` value is read by any code except `evaluate.py`, which refuses to run without `artefacts/frozen.json` and refuses to overwrite `holdout_result.json`.
2. `frozen.json` holds the rule text, a hash of the fitted tree, the 2024 medians, the baseline model hashes and the hash of the 2025 file.
3. The forbidden-field list in section 5 is checked by a test.
4. Medians and all fitted thresholds come from 2024 only.

## 13. Build tasks

| # | Task | Output | Done when |
|---|---|---|---|
| 1 | Commit this plan and `config/frozen.yaml` | `PLAN.md`, test that the two agree | committed before any 2025 download |
| 2 | Fetcher | `policymirror/fetch.py`, `config/manifest.csv` | 2024 and 2025 files hashed; reruns skip what exists |
| 3 | Load, scope and features | `policymirror/data.py` | scope counts by filter in `artefacts/scope.json`; fixture tests for DTI mapping, scope and groups |
| 4 | 2025 data-quality counts | `artefacts/scope.json` | in-scope count and blank-field rates, no outcome split |
| 5 | Power check | `artefacts/power_check.json` | section 9 result, Medhansh told if it trips |
| 6 | Fit and freeze | `policymirror/fit.py`, `artefacts/frozen.json`, `artefacts/rules.json` | six rules in words, baselines fitted, hashes written |
| 7 | One-time test | `policymirror/evaluate.py`, `artefacts/holdout_result.json` | verdict written once; rerun refuses |
| 8 | Deviations and fairness | `artefacts/fairness.json` | both breakdowns, both years, flags per section 11 |
| 9 | Write-up | `docs/FINDINGS.md`, `README.md` | every number traces to an artefact (test) |
| 10 | Static site | `policymirror/render.py`, `site/` | builds from artefacts, byte-identical rebuild, no external scripts |
| 11 | Checks | `make check` | ruff and pytest pass from a clean clone |

Nothing goes public (repo, push, deploy, post) without Medhansh's yes.

## Amendment 1 (27 Dec 2026, before freezing; no frozen number changes)

The lender-scouting table in section 2 was computed without the first-lien filter. With the full section 3 scope, U.S. Bank has 42,349 in-scope decisions in 2024 and 41,781 in 2025 (`artefacts/scope.json`, counted from scope fields only). It still meets the 40,000 floor, so the pick stands. The table is kept as it was run.
