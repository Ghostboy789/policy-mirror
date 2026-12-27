import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from policymirror import data

BASE = {"action_taken": "1", "open-end_line_of_credit": "2", "business_or_commercial_purpose": "2",
        "reverse_mortgage": "2", "lien_status": "1", "occupancy_type": "1", "construction_method": "1",
        "total_units": "1", "loan_purpose": "1", "debt_to_income_ratio": "40", "loan_to_value_ratio": "80",
        "income": "100", "loan_amount": "300000", "property_value": "375000", "loan_term": "360", "loan_type": "1",
        "conforming_loan_limit": "C", "preapproval": "2", "submission_of_application": "1",
        "ffiec_msa_md_median_family_income": "100000", "derived_ethnicity": "Not Hispanic or Latino",
        "derived_race": "White", "state_code": "MN", "county_code": "27053"}


def frame(*changes):
    return pd.DataFrame([{**BASE, **c} for c in changes])


def test_scope_funnel_drops_each_filter_once():
    df = frame({}, {"action_taken": "4"}, {"lien_status": "2"}, {"loan_purpose": "4"}, {"total_units": "5-24"},
               {"open-end_line_of_credit": "1"}, {"loan_purpose": "32"})
    kept, funnel = data.scope(df)
    assert len(kept) == 2 and funnel["all rows"] == 7 and funnel["loan_purpose"] == 2
    assert list(funnel.values()) == sorted(funnel.values(), reverse=True)


def test_dti_bands_map_to_midpoints_and_blanks_stay_blank():
    x = data.features(frame({"debt_to_income_ratio": "<20%"}, {"debt_to_income_ratio": "50%-60%"},
                            {"debt_to_income_ratio": ">60%"}, {"debt_to_income_ratio": "44"},
                            {"debt_to_income_ratio": "NA"}, {"debt_to_income_ratio": "Exempt"}))
    assert x["dti"].tolist()[:4] == [15, 55, 65, 44]
    assert x["dti"].isna().tolist()[4:] == [True, True]


def test_loan_to_income_missing_when_income_not_positive():
    x = data.features(frame({"income": "0"}, {"income": "-5"}, {"income": "50", "loan_amount": "100000"}))
    assert x["loan_to_income"].isna().tolist() == [True, True, False]
    assert x["loan_to_income"].iloc[2] == 2.0


def test_fill_uses_given_medians_only():
    x = data.features(frame({"loan_to_value_ratio": "NA"}, {}))
    filled = data.fill(x, {c: -7.0 for c in x})
    assert filled["cltv"].tolist() == [-7.0, 80.0]


def test_test_year_outcome_is_sealed_without_frozen(monkeypatch, tmp_path):
    monkeypatch.setattr(data, "FROZEN", tmp_path / "frozen.json")
    df = frame({"action_taken": "3"}, {})
    assert data.outcome(df, data.CFG["train_year"]).tolist() == [1, 0]
    with pytest.raises(data.Sealed):
        data.outcome(df, data.CFG["test_year"])


def test_income_band_and_race_group():
    df = frame({"income": "40"}, {"income": "79"}, {"income": "80"}, {"income": "120"}, {"income": "NA"},
               {"derived_ethnicity": "Hispanic or Latino", "derived_race": "Black or African American"},
               {"derived_race": "2 or more minority races"}, {"derived_race": "Race Not Available"})
    assert data.income_band(df).tolist()[:5] == ["Low", "Moderate", "Middle", "Upper", "Unknown"]
    assert data.race_group(df).tolist()[5:] == ["Hispanic or Latino", "Other", "Not available"]
    assert data.race_group(frame({"derived_race": "Black or African American"})).tolist() == ["Black"]


def test_feature_code_never_names_a_forbidden_field():
    src = (Path(data.__file__)).read_text()
    body = src[src.index("def features"):src.index("def fill")]
    for f in data.CFG["forbidden"]:
        assert not re.search(rf"['\"]{re.escape(f)}['\"]", body), f
    assert np.all(data.features(frame({})).columns == data.CFG["features"])
