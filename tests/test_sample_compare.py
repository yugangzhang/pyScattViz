"""Comparing samples curve by curve, and File Selection on a whole proposal.

Pointing File Selection at a proposal (or an experiment) used to stop with
"No reduction product folders were found here": it looked only in the folder
named. It now lists the reduction folders below it. Its *Compare samples* tab,
like Org Compare's *Pick curves per sample*, lets you choose samples and then
any curves of each.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from conftest import open_tab
from org_experiment import FLOW, make_flow
from streamlit.testing.v1 import AppTest

from pyscattviz.app.components import samplecompare
from pyscattviz.org import layouts

PAGES = Path(__file__).parents[1] / "src" / "pyscattviz" / "app" / "pages"


def _proposal(tmp_path: Path) -> Path:
    """A proposal shaped like CMS's: assets/, experiments/<run>/<det>/analysis."""
    proposal = tmp_path / "2026-3" / "pass-000002"
    make_flow(proposal / "experiments")
    for month in ("09", "10"):
        (proposal / "assets" / "pilatus2m-1" / "2026" / month).mkdir(parents=True)
    (proposal / "Org").mkdir()
    return proposal


# ---------------------------------------------------------------------------
# Tables
# ---------------------------------------------------------------------------


def test_reduction_folders_are_found_below_a_proposal_but_not_in_assets(tmp_path):
    proposal = _proposal(tmp_path)
    # A product folder planted in Bluesky's raw-asset store is not a reduction.
    (proposal / "assets" / "pilatus2m-1" / "2026" / "09" / "cir_avg").mkdir()
    homes = layouts.product_homes(proposal, depth=6)
    assert [h.relative_to(proposal).as_posix() for h in homes] == [
        "experiments/SY_flow/maxs/analysis",
        "experiments/SY_flow/saxs/analysis",
    ]


def test_frames_from_file_names_group_a_flow_run_into_one_sample():
    names = [
        "SY2_BW1_TCP_3_R0_T260.0_Tm47.8_p00_2026_11_28_13_30_09_10.00s_2588522_000000_saxs",
        "SY2_BW1_TCP_3_R0_T260.0_TmNA_p02_2026_11_28_13_31_09_10.00s_2588526_000000_saxs",
        "AgBH_10.00s_2588453_000000_saxs",
    ]
    table = samplecompare.frames_from_files(names, [f"/x/{n}.csv" for n in names], folder="run")
    assert list(table["sample"]) == ["SY2_BW1_TCP_3_R0", "SY2_BW1_TCP_3_R0", "AgBH"]
    assert list(table["kind"]) == ["insitu", "insitu", "static"]
    assert (table["folder"] == "run").all()
    assert samplecompare.newest_sample(table) == "SY2_BW1_TCP_3_R0"


def test_curves_of_a_run_are_labelled_by_their_time_and_kept_apart():
    names = [
        "SY2_BW1_TCP_3_R0_T260.0_TmNA_p02_2026_11_28_13_31_09_10.00s_2588526_000000_saxs",
        "SY2_BW1_TCP_3_R0_T260.0_Tm47.8_p00_2026_11_28_13_30_09_10.00s_2588522_000000_saxs",
    ]
    table = samplecompare.frames_from_files(names, ["/a.csv", "/b.csv"])
    ordered = samplecompare.in_order(table)
    assert list(ordered["stem"]) == names[::-1]  # by the clock, not as listed
    labels = samplecompare.curve_labels(ordered)
    assert list(labels.values())[0].startswith("t 0 s · ")
    assert list(labels.values())[1].startswith("t 60 s · ")
    # Two frames that would read the same are told apart.
    twice = pd.DataFrame(
        {"stem": ["a", "b"], "sample": "s", "kind": "static", "scan": [np.nan, np.nan]}
    )
    assert list(samplecompare.curve_labels(twice).values()) == ["a", "b"]
    same = twice.assign(scan=[7, 7])
    assert list(samplecompare.curve_labels(same).values()) == ["scan 7", "scan 7 (2)"]


def test_the_samples_of_several_orgs_are_told_apart_by_their_org():
    one = pd.DataFrame(
        {"folder": ["a", "a", "b"], "sample": ["s1", "s2", "s2"], "stem": list("xyz")}
    )
    two = pd.DataFrame({"folder": ["c"], "sample": ["s1"], "stem": ["w"]})
    table = samplecompare.across([("Run", one), ("Other", two), ("Run", two), ("Empty", None)])
    assert table["sample"].tolist() == [
        "Run ▸ s1",
        "Run ▸ a ▸ s2",  # in two folders of one org: the folder says which
        "Run ▸ b ▸ s2",
        "Other ▸ s1",
        "Run (2) ▸ s1",  # another org of the same name
    ]
    assert table["org"].tolist() == ["Run", "Run", "Run", "Other", "Run (2)"]
    assert samplecompare.across([]).empty


def test_normalising_divides_by_the_mean_in_the_window():
    q = np.linspace(0.1, 1.0, 10)
    iq = 2 * np.ones_like(q)
    assert np.allclose(samplecompare.normalised(q, iq, (0.3, 0.5)), 1.0)
    assert np.allclose(samplecompare.normalised(q, iq, (5, 6)), iq)  # nothing inside


# ---------------------------------------------------------------------------
# File Selection
# ---------------------------------------------------------------------------


def _file_selection(root: Path) -> AppTest:
    app = AppTest.from_file(str(PAGES / "03_File_Selection.py"), default_timeout=30)
    app.session_state["pyscattviz_file_root"] = str(root)
    return app.run()


def test_file_selection_lists_the_reduction_folders_below_a_proposal(tmp_path):
    proposal = _proposal(tmp_path)
    app = _file_selection(proposal)
    assert not app.exception
    assert not app.error, [e.value for e in app.error]
    home = next(s for s in app.selectbox if s.label.startswith("Reduction folder"))
    assert home.label.startswith("Reduction folder (2 found")
    assert set(home.options) == {
        "experiments/SY_flow/saxs/analysis",
        "experiments/SY_flow/maxs/analysis",
    }
    home.set_value(str(proposal / "experiments" / "SY_flow" / "saxs" / "analysis")).run()
    assert not app.exception
    next(b for b in app.button if b.label == "Scan filenames").click().run()
    assert not app.exception
    assert any("Selected 5 frame" in s.value for s in app.success)


def test_file_selection_compares_curves_of_samples(tmp_path):
    proposal = _proposal(tmp_path)
    app = _file_selection(proposal / "experiments" / "SY_flow" / "saxs" / "analysis")
    next(b for b in app.button if b.label == "Scan filenames").click().run()
    open_tab(app, "fs_view", "Compare samples")
    assert not app.exception
    samples = next(m for m in app.multiselect if m.key.startswith("fs_cmp_samples_"))
    assert set(samples.options) == {"SY2_BW1_TCP_3_R0", "SY2_BW1_TCP_3_R2_Ni10", "AgBH"}
    assert len(samples.value) == 1  # the sample measured last, not all of them
    samples.set_value(["SY2_BW1_TCP_3_R0", "AgBH"]).run()
    assert not app.exception
    run = next(m for m in app.multiselect if m.key.endswith("_SY2_BW1_TCP_3_R0"))
    assert len(run.options) == len([f for f in FLOW if f[0] == "SY2_BW1_TCP_3_R0"])
    assert len(run.value) == 1  # its newest curve
    chart = next(c for c in app.get("plotly_chart") if c.proto.id.endswith("-fs_cmp_overlay_chart"))
    assert len(json.loads(chart.proto.spec)["data"]) == 2  # a curve of each sample
    # The frames tab is still there, as it was.
    open_tab(app, "fs_view", "Selected frames")
    assert not app.exception
    assert any(b.label == "Add these files to the dataset basket" for b in app.button)


def test_file_selection_says_so_when_nothing_is_below(tmp_path):
    (tmp_path / "empty" / "nothing").mkdir(parents=True)
    app = _file_selection(tmp_path / "empty")
    assert not app.exception
    assert any("up to 6 levels below" in e.value for e in app.error)
