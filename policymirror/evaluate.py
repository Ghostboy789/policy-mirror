"""The one-time 2025 test, then deviations and the fairness breakdowns."""
import hashlib
import json
import pickle
import sys
from pathlib import Path

import numpy as np

from policymirror import data, fetch, fit, stats
from policymirror.data import CFG, ROOT

ART = ROOT / "artefacts"
RESULT = ART / "holdout_result.json"
REASONS = {"1": "Debt-to-income ratio", "2": "Employment history", "3": "Credit history", "4": "Collateral",
           "5": "Insufficient cash", "6": "Unverifiable information", "7": "Application incomplete",
           "8": "Mortgage insurance denied", "9": "Other", "10": "Not applicable"}


def pct(x):
    return round(float(x) * 100, 2)


def load_models(model_path, frozen):
    blob = Path(model_path).read_bytes()
    assert hashlib.sha256(blob).hexdigest() == frozen["models_pickle_sha256"], "models changed since the freeze"
    models = pickle.loads(blob)
    assert fit.tree_hash(models["rules"]) == frozen["rules_tree_sha256"]
    return models


def year_frame(raw_dir, year, frozen):
    path = Path(raw_dir) / f"hmda_{year}_{CFG['lei']}.csv"
    if year == CFG["test_year"]:
        assert fetch.sha256(path) == frozen["test_file_sha256"], "test file changed since the freeze"
    df, _ = data.scope(data.read(path))
    return df, data.fill(data.features(df), frozen["medians_2024"]), data.outcome(df, year)


def score(y, pred, clusters):
    m = stats.confusion(y, pred)
    ag, kap = stats.agreement_kappa(m)
    wil = stats.wilson(m[0] + m[3], m.sum())
    boot_ag, boot_k = stats.cluster_bootstrap(y, pred, clusters, CFG["bootstrap_draws"], CFG["seed"])
    wider = wil if stats.width(wil) >= stats.width(boot_ag) else boot_ag
    return {"agreement": pct(ag), "kappa": round(float(kap), 4), "rules_deny_rate": pct(pred.mean()),
            "wilson": [pct(v) for v in wil], "county_bootstrap": [pct(v) for v in boot_ag],
            "wider_interval": [pct(v) for v in wider], "wider_is": "wilson" if wider is wil else "county_bootstrap",
            "kappa_interval": [round(float(v), 4) for v in boot_k],
            "confusion": {"both_deny": int(m[0]), "rules_deny_bank_approve": int(m[1]),
                          "rules_approve_bank_deny": int(m[2]), "both_approve": int(m[3])}}


def verdict(s):
    checks = {"agreement_at_bar": s["agreement"] >= CFG["bar_agreement"],
              "agreement_floor": s["wider_interval"][0] >= CFG["floor_agreement"],
              "kappa_floor": s["kappa_interval"][0] >= CFG["floor_kappa"]}
    return ("PASS" if all(checks.values()) else "FAIL"), checks


def per_rule(models, x, y, frozen):
    leaf = models["rules"].apply(x)
    out = []
    for r in frozen["rules"]:
        hit = leaf == r["node"]
        out.append({**{k: r[k] for k in ("node", "conditions", "decision", "rows", "deny_share")},
                    "test_rows": int(hit.sum()), "test_bank_deny_share": round(float(y[hit].mean()), 4)})
    return out


def open_test(raw_dir, model_path):
    if RESULT.exists():
        sys.exit("holdout_result.json exists: the test has been run")
    frozen = json.loads((ART / "frozen.json").read_text())
    models = load_models(model_path, frozen)
    df, x, y = year_frame(raw_dir, CFG["test_year"], frozen)
    clusters = data.county(df).to_numpy()
    preds = {"rules": fit.decide(models["rules"], x), "approve_everyone": np.zeros(len(y), int),
             "one_rule": fit.decide(models["one_rule"], x), "boosted": fit.decide(models["boosted"], x)}
    scores = {k: score(y, p, clusters) for k, p in preds.items()}
    v, checks = verdict(scores["rules"])
    refit = fit.tree(len(x), CFG["max_leaves"]).fit(x, y)  # diagnostic only, after the verdict is fixed
    ag_refit, k_refit = stats.agreement_kappa(stats.confusion(y, fit.decide(refit, x)))
    res = {"verdict": v, "checks": checks, "test_year": CFG["test_year"], "test_rows": len(y),
           "bank_deny_rate": pct(y.mean()), "scores": scores, "per_rule": per_rule(models, x, y, frozen),
           "diagnostic_refit_2025": {"agreement": pct(ag_refit), "kappa": round(float(k_refit), 4),
                                     "rules": fit.rules(refit, list(x.columns))}}
    RESULT.write_text(json.dumps(res, indent=2) + "\n")
    return res


def group_table(y, pred, groups, ref, reasons):
    rows = []
    r_mask = groups == ref
    ref_ok = (pred == 0) & r_mask
    for g in sorted(set(groups)):
        m = groups == g
        ok = (pred == 0) & m       # rules approve
        no = (pred == 1) & m       # rules deny
        n, n_ok, n_no = int(m.sum()), int(ok.sum()), int(no.sum())
        ud, ua = int((y[ok] == 1).sum()), int((y[no] == 0).sum())
        row = {"group": g, "applications": n, "bank_deny_rate": pct(y[m].mean()), "rules_deny_rate": pct(pred[m].mean()),
               "agreement": pct((y[m] == pred[m]).mean()),
               "agreement_wilson": [pct(v) for v in stats.wilson(int((y[m] == pred[m]).sum()), n)],
               "unexplained_denial_rate": pct(ud / n_ok) if n_ok else None,
               "unexplained_denial_wilson": [pct(v) for v in stats.wilson(ud, n_ok)] if n_ok else None,
               "unexplained_denials": ud,
               "unexplained_approval_rate": pct(ua / n_no) if n_no else None,
               "unexplained_approval_wilson": [pct(v) for v in stats.wilson(ua, n_no)] if n_no else None,
               "unexplained_approvals": ua}
        if g != ref and n_ok:
            gap = ud / n_ok - (y[ref_ok] == 1).mean()
            iv = stats.newcombe(ud, n_ok, int((y[ref_ok] == 1).sum()), int(ref_ok.sum()))
            row["gap_vs_reference_points"] = pct(gap)
            row["gap_interval"] = [pct(v) for v in iv]
            row["flagged"] = bool(n >= CFG["min_group_flag"] and gap * 100 >= CFG["flag_gap_points"] and iv[0] > 0)
        top = reasons[ok & m & (y == 1)].value_counts(normalize=True).head(3)
        row["top_reasons_unexplained_denials"] = {REASONS.get(k, k): round(float(v), 3) for k, v in top.items()}
        rows.append(row)
    return rows


def fairness(raw_dir, model_path):
    frozen = json.loads((ART / "frozen.json").read_text())
    assert RESULT.exists(), "run the test first"
    models = load_models(model_path, frozen)
    out = {}
    for year in (CFG["train_year"], CFG["test_year"]):
        df, x, y = year_frame(raw_dir, year, frozen)
        pred = fit.decide(models["rules"], x)
        reasons = df["denial_reason-1"]
        dn = y == 1
        explained = reasons[dn & (pred == 1)].value_counts(normalize=True)
        unexplained = reasons[dn & (pred == 0)].value_counts(normalize=True)
        out[str(year)] = {
            "income_band": group_table(y, pred, data.income_band(df).to_numpy(), "Upper", reasons),
            "race_ethnicity": group_table(y, pred, data.race_group(df).to_numpy(), "White", reasons),
            "denial_reasons": {"explained_denials": {REASONS.get(k, k): round(float(v), 3) for k, v in explained.items()},
                               "unexplained_denials": {REASONS.get(k, k): round(float(v), 3)
                                                       for k, v in unexplained.items()}},
        }
    (ART / "fairness.json").write_text(json.dumps(out, indent=2) + "\n")
    return out


if __name__ == "__main__":
    step, raw, model = sys.argv[1:4]
    res = open_test(raw, model) if step == "test" else fairness(raw, model)
    print(json.dumps(res if step == "fairness" else {k: res[k] for k in ("verdict", "checks")} | {
        "rules": res["scores"]["rules"]}, indent=2)[:4000])
