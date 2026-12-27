"""Scope, features and groups. The only place that turns action_taken into an outcome is `outcome()`."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
CFG = yaml.safe_load((ROOT / "config/frozen.yaml").read_text())
FROZEN = ROOT / "artefacts/frozen.json"

SCOPE = [  # (column, allowed values), applied in this order so the drop counts read as a funnel
    ("action_taken", {str(a) for a in CFG["actions"]}),
    ("open-end_line_of_credit", {"2"}),
    ("business_or_commercial_purpose", {"2"}),
    ("reverse_mortgage", {"2"}),
    ("lien_status", {"1"}),
    ("occupancy_type", {"1"}),
    ("construction_method", {"1"}),
    ("total_units", {"1", "2", "3", "4"}),
    ("loan_purpose", {str(p) for p in CFG["purposes"]}),
]
RACE_OTHER = {"American Indian or Alaska Native", "Native Hawaiian or Other Pacific Islander", "2 or more minority races"}


class Sealed(RuntimeError):
    pass


def read(path):
    return pd.read_csv(path, dtype=str, keep_default_na=False, low_memory=False)


def scope(raw):
    """In-scope rows and the funnel of rows left after each filter."""
    keep = pd.Series(True, index=raw.index)
    funnel = {"all rows": int(len(raw))}
    for col, ok in SCOPE:
        keep &= raw[col].isin(ok)
        funnel[col] = int(keep.sum())
    return raw[keep].reset_index(drop=True), funnel


def number(s):
    return pd.to_numeric(s.replace({"NA": None, "Exempt": None, "": None}), errors="coerce")


def dti(s):
    bands = CFG["dti_bands"]
    return number(s.map(lambda v: bands.get(v, v)))


def features(df):
    """The twelve pre-decision features, unfilled. Nothing protected, nothing post-decision."""
    income = number(df["income"])
    amount = number(df["loan_amount"])
    x = pd.DataFrame({
        "dti": dti(df["debt_to_income_ratio"]),
        "cltv": number(df["loan_to_value_ratio"]),
        "income": income,
        "loan_amount": amount,
        "property_value": number(df["property_value"]),
        "loan_to_income": (amount / (income * 1000)).where(income > 0),
        "loan_term": number(df["loan_term"]),
        "purpose": number(df["loan_purpose"]),
        "loan_type": number(df["loan_type"]),
        "conforming": (df["conforming_loan_limit"] == "C").astype(float),
        "preapproval": (df["preapproval"] == "1").astype(float),
        "direct": (df["submission_of_application"] == "1").astype(float),
    })
    assert list(x.columns) == CFG["features"]
    return x


def fill(x, medians):
    return x.fillna(pd.Series(medians))


def outcome(df, year):
    """deny = 1 if the bank denied. Test-year outcomes stay sealed until the rules are frozen."""
    if year == CFG["test_year"] and not FROZEN.exists():
        raise Sealed(f"{year} outcomes are sealed until artefacts/frozen.json exists")
    return (df["action_taken"] == str(CFG["deny_action"])).astype(int).to_numpy()


def income_band(df):
    ratio = number(df["income"]) * 1000 / number(df["ffiec_msa_md_median_family_income"]) * 100
    lo, mid, hi = CFG["income_bands"]
    band = np.select([ratio < lo, ratio < mid, ratio < hi, ratio >= hi], ["Low", "Moderate", "Middle", "Upper"],
                     default="Unknown")
    return pd.Series(band, index=df.index)


def race_group(df):
    eth, race = df["derived_ethnicity"], df["derived_race"]
    g = race.map(lambda r: "Other" if r in RACE_OTHER else r)
    g = g.replace({"Black or African American": "Black", "Race Not Available": "Not available", "Free Form Text Only":
                   "Not available"})
    return g.where(eth != "Hispanic or Latino", "Hispanic or Latino")


def county(df):
    return df["state_code"] + df["county_code"]


def blank_rates(df):
    x = features(df)
    return {c: round(float(x[c].isna().mean()), 4) for c in x}


if __name__ == "__main__":
    import sys
    out = {}
    for p in sys.argv[2:]:
        d, funnel = scope(read(p))
        out[Path(p).name] = {"funnel": funnel, "in_scope": int(len(d)), "blank_rates": blank_rates(d)}
    Path(sys.argv[1]).write_text(json.dumps(out, indent=2) + "\n")
