import json

import numpy as np
import pandas as pd
import pytest

from policymirror import evaluate, fit
from policymirror.data import CFG


def toy():
    rng = np.random.default_rng(1)
    n = 5000
    x = pd.DataFrame({c: rng.normal(size=n) for c in CFG["features"]})
    x["dti"] = rng.choice([15, 25, 33, 40, 45, 55, 65], n)
    y = ((x["dti"] >= 50) | (x["income"] < -1.5)).astype(int).to_numpy()
    return x, y


def test_tree_has_at_most_six_rules_that_cover_every_row():
    x, y = toy()
    t = fit.tree(len(x), CFG["max_leaves"]).fit(x, y)
    rs = fit.rules(t, list(x.columns))
    assert len(rs) <= CFG["max_leaves"]
    assert sum(r["rows"] for r in rs) == len(x)
    assert {r["node"] for r in rs} == set(t.apply(x))


def test_rule_words():
    assert fit.condition("dti", ">", 52.0) == "DTI 50% or more"
    assert fit.condition("dti", "<=", 52.0) == "DTI under 50%"
    assert fit.condition("dti", ">", 43.5) == "DTI 44% or more"
    assert fit.condition("dti", "<=", 29.0) == "DTI under 30%"
    assert fit.condition("income", "<=", 28.5) == "income at most $28k"
    assert fit.condition("purpose", ">", 31.5) == "purpose is cash-out refinance"
    assert fit.condition("loan_type", ">", 1.5) == "loan type is FHA or VA or USDA"
    assert fit.condition("preapproval", "<=", 0.5) == "not preapproval requested"


def test_tree_hash_is_stable_across_refits():
    x, y = toy()
    a = fit.tree(len(x), 6).fit(x, y)
    b = fit.tree(len(x), 6).fit(x, y)
    assert fit.tree_hash(a) == fit.tree_hash(b)


def test_verdict_needs_all_three_legs():
    ok = {"agreement": 90.4, "wider_interval": [89.9, 90.9], "kappa_interval": [0.45, 0.5]}
    assert evaluate.verdict(ok)[0] == "PASS"
    assert evaluate.verdict({**ok, "agreement": 89.99})[0] == "FAIL"
    assert evaluate.verdict({**ok, "wider_interval": [88.9, 90.9]})[0] == "FAIL"
    assert evaluate.verdict({**ok, "kappa_interval": [0.39, 0.5]})[0] == "FAIL"


def test_open_test_refuses_to_rerun(monkeypatch, tmp_path):
    done = tmp_path / "holdout_result.json"
    done.write_text(json.dumps({"verdict": "FAIL"}))
    monkeypatch.setattr(evaluate, "RESULT", done)
    with pytest.raises(SystemExit):
        evaluate.open_test("unused", "unused")
