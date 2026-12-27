# Findings

Every number here comes from a file in `artefacts/`; `tests/test_docs.py` checks that.

## The test: PASS

Six rules fitted on U.S. Bank's 2024 mortgage decisions agreed with the bank on 91.86% of its 41,781 in-scope decisions in 2025. The wider 95% interval (county bootstrap, 2,000 draws) runs from 91.36% to 92.33%. Cohen's kappa was 0.4795, with an interval of 0.4598 to 0.4981. All three legs of the pass rule held: agreement at least 90.0%, the interval's low end at least 89.0%, and kappa's low end at least 0.40. The test was run once, under [`PLAN.md`](../PLAN.md), which was committed before the 2025 file was downloaded.

## The six rules

Fitted once on 42,349 decisions from 2024, when the bank denied 11.87% of them.

| # | Rule | Says | 2024 rows | Bank denied, 2024 | 2025 rows | Bank denied, 2025 |
|---|---|---|---|---|---|---|
| 1 | DTI under 50%, income at most $28k | deny | 482 | 56.6% | 433 | 54.0% |
| 2 | DTI under 50%, income above $28k, purchase or refinance | approve | 36,537 | 6.3% | 35,406 | 5.7% |
| 3 | DTI under 50%, income above $28k, cash-out refinance | approve | 3,027 | 21.7% | 3,698 | 15.4% |
| 4 | DTI 50% or more, conventional, property value at most $1,540,000 | deny | 1,231 | 94.0% | 1,133 | 92.5% |
| 5 | DTI 50% or more, conventional, property value above $1,540,000 | deny | 438 | 62.1% | 562 | 55.3% |
| 6 | DTI 50% or more, FHA, VA or USDA | deny | 634 | 54.4% | 549 | 47.0% |

Read plainly, the policy is two lines: **deny if DTI is 50% or more, or if income is $28k or less; otherwise approve.** The tree split rules 4 to 6 and rules 2 and 3 because their deny shares differ, but each pair gives the same decision.

## What the result says

1. **The pass is narrower than 91.9% sounds.** Approving everyone scores 89.40% in 2025, because the bank denied only 10.6%. The six rules add 2.5 points over that. Kappa, which strips out agreement by chance, is 0.48: moderate, not strong.
2. **One rule does almost all of the work.** A single cut, DTI 50% or more, scores 91.77% (kappa 0.4452). The other five rules add 0.09 points of agreement.
3. **Readability costs about one point.** An unrestricted boosted model on the same twelve fields scores 92.82% (kappa 0.5261).
4. **The policy did not drift.** The same method refitted on 2025 scores 91.93%, almost the same as the frozen 2024 rules, and finds the same DTI and income cuts. What the rules miss is what HMDA does not publish, not a change of policy.
5. **Where the rules and the bank disagree.** The rules approved 2,577 applications the bank denied and denied 826 it approved. Among the bank's denials that the rules call approvals, the bank's first reason was collateral in 38.4%, credit history in 21.0% and unverifiable information in 17.3%; DTI was given in only 2.8%. Among the denials the rules agree with, DTI was the reason in 75.1%. The appraisal, the credit file and the verification step are exactly the parts of the decision public HMDA leaves out.

## Who sits in the disagreement

An **unexplained denial** is a bank denial that the rules would approve. The rate below is unexplained denials as a share of all applications the rules approve, so it compares applicants who look alike on DTI, income, purpose and loan type.

**By race and ethnicity, 2025** (reference: non-Hispanic White)

| Group | Applications | Bank denied | Unexplained-denial rate | Gap, points (95% interval) | Flagged |
|---|---|---|---|---|---|
| White | 24,040 | 9.36% | 5.88% | reference | |
| Black | 1,637 | 23.95% | 16.82% | +10.94 (9.07 to 12.99) | yes |
| Hispanic or Latino | 3,502 | 17.62% | 10.79% | +4.91 (3.83 to 6.08) | yes |
| Asian | 6,887 | 8.07% | 4.82% | −1.06 (−1.64 to −0.44) | no |
| Joint | 1,374 | 8.30% | 4.87% | −1.01 (−2.10 to 0.34) | no |
| Other | 186 | 20.43% | 12.12% | +6.25 (2.10 to 12.11) | too few to flag |
| Not available | 4,155 | 11.07% | 6.91% | +1.04 (0.22 to 1.93) | no |

**By income band, 2025** (income against the area median; reference: upper)

| Band | Applications | Bank denied | Unexplained-denial rate | Gap, points (95% interval) | Flagged |
|---|---|---|---|---|---|
| Upper (120%+) | 23,116 | 7.01% | 5.06% | reference | |
| Middle (80 to 120%) | 7,826 | 9.99% | 6.86% | +1.80 (1.17 to 2.46) | no |
| Moderate (50 to 80%) | 6,668 | 14.67% | 9.71% | +4.65 (3.88 to 5.46) | yes |
| Low (under 50%) | 3,347 | 29.40% | 11.88% | +6.82 (5.54 to 8.22) | yes |
| Unknown | 824 | 7.65% | 6.77% | +1.70 (0.14 to 3.66) | no |

The same groups are flagged in 2024, with gaps of the same size: Black +10.99, Hispanic or Latino +5.38, low income +9.89, moderate +5.12. 2024 also flags middle income (+2.80) and race not available (+2.70), which fall under the 2.0-point bar in 2025.

Among Black applicants' unexplained denials in 2025, credit history and collateral were each the first reason in 31.1%. For White applicants, collateral led at 42.8% and credit history was 19.8%.

**How to read a flag.** Among applicants the six rules would approve, the bank denied these groups more often. Public HMDA has no credit score, assets, employment record or appraisal detail, and credit history is the reason the bank gives most often for these denials. So a flag shows where a fair-lending review would look first. It is not a finding of discrimination, and this project cannot make one.

## Limits

- HMDA has no repayment outcome. This shows what the policy looks like, not whether it is a good one.
- One bank, one product scope (closed-end, first lien, owner-occupied, purchase or refinance), two years.
- The lender was picked using 2024 fits, so that the test could go either way (see PLAN.md section 2). No 2025 row was read before the freeze.
- DTI is reported in bands below 36% and above 49%, so a cut can only fall on a band edge.
