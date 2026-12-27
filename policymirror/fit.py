"""Power check, the six-rule tree, the baselines and the freeze. Reads 2024 outcomes only."""
import hashlib
import json
import math
import pickle
import sys
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.tree import DecisionTreeClassifier

from policymirror import data, stats
from policymirror.data import CFG, ROOT

ART = ROOT / "artefacts"
PURPOSE = {1: "home purchase", 31: "refinance", 32: "cash-out refinance"}
LOAN_TYPE = {1: "conventional", 2: "FHA", 3: "VA", 4: "USDA"}
UNIT = {"dti": "%", "cltv": "%", "income": "k", "loan_amount": "", "property_value": "", "loan_term": " months"}
LABEL = {"dti": "DTI", "cltv": "CLTV", "income": "income", "loan_amount": "loan amount", "property_value": "property value",
         "loan_to_income": "loan-to-income", "loan_term": "term"}


def tree(n_rows, leaves):
    return DecisionTreeClassifier(max_leaf_nodes=leaves, min_samples_leaf=math.ceil(CFG["min_leaf_share"] * n_rows),
                                  criterion="gini", random_state=CFG["seed"])


def boosted():
    return HistGradientBoostingClassifier(random_state=CFG["seed"])


def decide(model, x):
    p = model.predict_proba(x)[:, 1]
    return (p > CFG["leaf_deny_threshold"]).astype(int)


def tree_hash(t):
    s = t.tree_
    h = hashlib.sha256()
    for arr in (s.feature, s.threshold, s.children_left, s.children_right, s.value):
        h.update(np.ascontiguousarray(arr).tobytes())
    return h.hexdigest()


def condition(name, op, thr):
    """One split in words. Whole-number and coded features are rounded only in the words, never in scoring."""
    if name in ("conforming", "preapproval", "direct"):
        word = {"conforming": "conforming loan", "preapproval": "preapproval requested", "direct": "applied direct"}
        return word[name] if op == ">" else "not " + word[name]
    codes = {"purpose": PURPOSE, "loan_type": LOAN_TYPE}.get(name)
    if codes:
        keep = [v for k, v in codes.items() if (k > thr) == (op == ">")]
        return f"{name.replace('_', ' ')} is " + " or ".join(keep)
    lab, unit = LABEL[name], UNIT.get(name, "")
    if name == "dti":  # reported DTI is banded below 36 and above 49, so name the band edge the cut falls on
        edges = [(15, 20), (25, 20), (33, 30)] + [(v, v) for v in range(36, 50)] + [(55, 50), (65, 60)]
        nxt = next(e for v, e in edges if v > thr)
        if nxt == 20 and thr < 15:
            return "DTI 20% or more" if op == ">" else "DTI under 20%"
        return f"DTI {nxt}% or more" if op == ">" else f"DTI under {nxt}%"
    if name == "income" and abs(thr - round(thr)) == 0.5:
        return f"income {'above' if op == '>' else 'at most'} ${math.floor(thr)}k"
    if name == "loan_to_income":
        return f"{lab} {'above' if op == '>' else 'at most'} {thr:.2f}"
    if name in ("dti", "cltv", "loan_term", "income") and abs(thr - round(thr)) == 0.5:
        n = math.floor(thr) + (1 if op == ">" else 0)
        return f"{lab} {'at least' if op == '>' else 'at most'} {n:,}{unit}"
    if name in ("loan_amount", "property_value"):
        return f"{lab} {'above' if op == '>' else 'at most'} ${thr:,.0f}"
    return f"{lab} {'above' if op == '>' else 'at most'} {thr:,.2f}{unit}"


def rules(t, names):
    """Each leaf as a rule: merged conditions per feature, rows, deny share and decision."""
    s = t.tree_
    out = []

    def walk(node, path):
        if s.children_left[node] == -1:
            bounds = {}
            for f, op, thr in path:  # keep the tightest bound per feature and direction
                key = (f, op)
                if key not in bounds or (op == ">" and thr > bounds[key]) or (op == "<=" and thr < bounds[key]):
                    bounds[key] = thr
            words = [condition(names[f], op, thr) for (f, op), thr in sorted(bounds.items())]
            share = float(s.value[node][0][1])  # sklearn stores class shares at each node
            out.append({"node": int(node), "conditions": words, "rows": int(s.n_node_samples[node]),
                        "deny_share": round(share, 4), "decision": "deny" if share > CFG["leaf_deny_threshold"]
                        else "approve", "splits": [[names[f], op, float(thr)] for f, op, thr in path]})
            return
        f, thr = int(s.feature[node]), float(s.threshold[node])
        walk(s.children_left[node], path + [(f, "<=", thr)])
        walk(s.children_right[node], path + [(f, ">", thr)])

    walk(0, [])
    return out


def train_frame(raw_dir):
    df, _ = data.scope(data.read(Path(raw_dir) / f"hmda_{CFG['train_year']}_{CFG['lei']}.csv"))
    x = data.features(df)
    medians = {c: float(v) for c, v in x.median().items()}
    return df, data.fill(x, medians), data.outcome(df, CFG["train_year"]), medians


def power_check(raw_dir):
    df, x, y, _ = train_frame(raw_dir)
    rng = np.random.default_rng(CFG["seed"])
    half = rng.permutation(len(df)) < len(df) // 2
    t = tree(half.sum(), CFG["max_leaves"]).fit(x[half], y[half])
    pred = decide(t, x[~half])
    ag_iv, k_iv = stats.cluster_bootstrap(y[~half], pred, data.county(df)[~half].to_numpy(), CFG["bootstrap_draws"],
                                          CFG["seed"])
    test_rows = json.loads((ART / "scope.json").read_text())[f"hmda_{CFG['test_year']}_{CFG['lei']}.csv"]["in_scope"]
    scale = math.sqrt((~half).sum() / test_rows)
    ag, kap = stats.agreement_kappa(stats.confusion(y[~half], pred))
    out = {"scored_half_rows": int((~half).sum()), "expected_test_rows": test_rows,
           "half_agreement": round(float(ag) * 100, 2), "half_kappa": round(float(kap), 3),
           "expected_agreement_halfwidth_points": round(stats.width(ag_iv) / 2 * 100 * scale, 3),
           "expected_kappa_halfwidth": round(stats.width(k_iv) / 2 * scale, 4)}
    out["trips"] = bool(out["expected_agreement_halfwidth_points"] >= CFG["power_halfwidth_limit_points"]
                        or out["expected_kappa_halfwidth"] >= CFG["power_halfwidth_limit_kappa"])
    (ART / "power_check.json").write_text(json.dumps(out, indent=2) + "\n")
    return out


def freeze(raw_dir, model_path):
    if (ART / "frozen.json").exists():
        sys.exit("frozen.json exists: the rules are already frozen")
    _df, x, y, medians = train_frame(raw_dir)
    names = list(x.columns)
    six = tree(len(x), CFG["max_leaves"]).fit(x, y)
    one = tree(len(x), 2).fit(x, y)
    gbm = boosted().fit(x, y)
    assert six.get_n_leaves() <= CFG["max_leaves"]
    models = {"rules": six, "one_rule": one, "boosted": gbm}
    blob = pickle.dumps(models)
    Path(model_path).write_bytes(blob)
    man = {r.split(",")[0]: r.split(",")[5] for r in (ROOT / "config/manifest.csv").read_text().splitlines()[1:]}
    train = {}
    for k, m in [("approve_everyone", None)] + list(models.items()):
        pred = np.zeros(len(y), int) if m is None else decide(m, x)
        ag, kap = stats.agreement_kappa(stats.confusion(y, pred))
        train[k] = {"agreement": round(float(ag) * 100, 2), "kappa": round(float(kap), 3),
                    "deny_rate": round(float(pred.mean()) * 100, 2)}
    frozen = {
        "lender_lei": CFG["lei"], "train_rows": len(y), "train_deny_rate": round(float(y.mean()) * 100, 2),
        "rules": rules(six, names), "rules_tree_sha256": tree_hash(six), "one_rule_tree_sha256": tree_hash(one),
        "models_pickle_sha256": hashlib.sha256(blob).hexdigest(), "medians_2024": medians,
        "train_fit": train,
        "test_file_sha256": man[f"hmda_{CFG['test_year']}_{CFG['lei']}.csv"],
    }
    (ART / "rules.json").write_text(json.dumps(frozen["rules"], indent=2) + "\n")
    (ART / "frozen.json").write_text(json.dumps(frozen, indent=2) + "\n")
    return frozen


if __name__ == "__main__":
    step, raw = sys.argv[1], sys.argv[2]
    print(json.dumps(power_check(raw) if step == "power" else freeze(raw, sys.argv[3]), indent=2))
