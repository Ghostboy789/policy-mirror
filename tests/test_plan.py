"""The numbers fixed in PLAN.md and config/frozen.yaml must agree."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PLAN = (ROOT / "PLAN.md").read_text()
CFG = yaml.safe_load((ROOT / "config/frozen.yaml").read_text())


def has(text):
    assert text in PLAN, f"plan is missing: {text!r}"


def test_frozen_numbers():
    has(f"LEI {CFG['lei']}")
    has(f"| Train | {CFG['train_year']} |")
    has(f"| **Test** | **{CFG['test_year']}** |")
    has(f"`max_leaf_nodes` = {CFG['max_leaves']}")
    has(f"`min_samples_leaf` = {CFG['min_leaf_share']:.0%} of train rows")
    has(f"deny share is above {CFG['leaf_deny_threshold']}")
    has(f"`random_state` {CFG['seed']}")
    has(f"{CFG['bootstrap_draws']:,} draws, seed **{CFG['seed']}**")
    has(f"at least **{CFG['bar_agreement']:.1f}%**")
    has(f"at least **{CFG['floor_agreement']:.1f}%**")
    has(f"at least **{CFG['floor_kappa']:.2f}**")
    has(f"**{CFG['power_halfwidth_limit_points']:.1f} points or more**")
    has(f"**{CFG['power_halfwidth_limit_kappa']:.2f} or more**")
    has(f"at least **{CFG['flag_gap_points']:.1f} points**")
    has(f"under {CFG['min_group_flag']} test applications")
    lo, mid, hi = CFG["income_bands"]
    has(f"low under {lo}%, moderate {lo}% to under {mid}%, middle {mid}% to under {hi}%, upper {hi}% or more")


def test_dti_bands_and_features():
    for band, mid in CFG["dti_bands"].items():
        has(f"{band} → {mid}")
    for f in CFG["features"]:
        has(f"| {f} |")
    # Post-decision fields must be named in the plan's forbidden list.
    for f in CFG["forbidden"][CFG["forbidden"].index("interest_rate"):]:
        has(f"`{f}`")
