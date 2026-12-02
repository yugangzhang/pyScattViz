"""The Org pages, run as a user would: a data folder looked at (no
pyDataOrg needed), an org made and opened, a model asked — on a small
experiment written to disk, with a stand-in for the model."""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

import numpy as np
import pytest
import streamlit as st
from org_experiment import make_copied, make_experiment, make_transmission, write_products
from streamlit.testing.v1 import AppTest

from pyscattviz.masking import MaskRegion, MaskSet
from pyscattviz.org import ask, store

PAGES = Path(__file__).parents[1] / "src" / "pyscattviz" / "app" / "pages"
has_pydataorg = importlib.util.find_spec("pyDataOrg") is not None
needs_pydataorg = pytest.mark.skipif(not has_pydataorg, reason="pyDataOrg not importable")


@pytest.fixture(scope="module")
def experiment(tmp_path_factory):
    return make_experiment(tmp_path_factory.mktemp("pages"))


def _page(name: str, experiment=None) -> AppTest:
    app = AppTest.from_file(str(PAGES / name), default_timeout=20)
    if experiment is not None:
        app.session_state["svorg_source"] = {
            "layout": "cms",
            "root": str(experiment),
            "options": {},
        }
    return app.run()


def _ok(app: AppTest) -> AppTest:
    assert not app.exception, [e.message for e in app.exception]
    return app


def _charts(app: AppTest) -> list:
    return [c for c in app.get("plotly_chart")]


def _figure(app: AppTest, key: str) -> dict:
    chart = next(c for c in _charts(app) if c.proto.id.endswith(f"-{key}"))
    return json.loads(chart.proto.spec)


def _button(app: AppTest, label: str):
    return next(b for b in app.button if b.label == label)


def _save(app: AppTest, key: str, panel: str, what: str, fmt: str) -> list:
    """Save *panel* of a page's save panel as *what* in *fmt*; returns the
    files of that format written under the output root."""
    app.selectbox(key=f"{key}_panel").set_value(panel).run()
    app.selectbox(key=f"{key}_save_what").set_value(what).run()
    app.selectbox(key=f"{key}_save_format").set_value(fmt).run()
    next(b for b in app.button if b.key == f"{key}_save_save").click().run()
    _ok(app)
    return sorted(Path(os.environ["PYSCATTVIZ_OUTPUT_DIR"]).rglob(f"*.{fmt}"))


def _stand_in(script: str) -> ask.Backend:
    return ask.Backend("stand-in", "stand-in", (sys.executable, "-c", script), model="echo")


def _with_model(monkeypatch, backend: ask.Backend) -> None:
    monkeypatch.setattr(ask, "backends", lambda *a, **k: [backend])
    st.cache_resource.clear()


# ---------------------------------------------------------------------------
# A folder, looked at
# ---------------------------------------------------------------------------


def test_pages_point_to_org_when_nothing_is_open():
    for name in (
        "15_Org_Overview.py",
        "16_Org_Sample.py",
        "17_Org_Compare.py",
        "18_Org_In_situ.py",
    ):
        app = _ok(_page(name))
        assert any("No data folder is open" in i.value for i in app.info), name


def test_overview(experiment):
    app = _ok(_page("15_Org_Overview.py", experiment))
    metrics = {m.label: m.value for m in app.metric}
    assert metrics["reduced (I(q))"] == "14" and metrics["still to reduce"] == "3"
    assert metrics["raw frames"] == "22"


def test_one_sample_static_and_in_situ(experiment):
    app = _ok(_page("16_Org_Sample.py", experiment))
    assert app.selectbox(key="svorg_one_folder").value == "3_spincoating"
    assert app.selectbox(key="svorg_one_sample").value == "spin_D"
    assert app.slider(key="svorg_one_frame").value == 4  # its last frame
    app.selectbox(key="svorg_one_folder").set_value("2_Humidity").run()
    app.selectbox(key="svorg_one_sample").set_value("film_C_humid_70C").run()
    assert _ok(app).slider(key="svorg_one_frame").value == 2  # a shorter run
    app.selectbox(key="svorg_one_folder").set_value("1_Static").run()
    app.selectbox(key="svorg_one_sample").set_value("film_A1").run()
    app.select_slider(key="svorg_one_th").set_value("0.1").run()
    _ok(app)
    repeat = app.selectbox(key="svorg_one_repeat")
    assert repeat.options == ["scan 1000601", "scan 1000605"]
    assert len(_charts(app)) == 4


def test_one_sample_tells_spots_apart_by_y(tmp_path):
    app = AppTest.from_file(str(PAGES / "16_Org_Sample.py"), default_timeout=20)
    app.session_state["svorg_source"] = {
        "layout": "cms",
        "root": str(make_transmission(tmp_path)),
        "options": {},
    }
    _ok(app.run())
    app.selectbox(key="svorg_one_sample").set_value("AY_S5_180SC_DBR").run()
    spot = _ok(app).selectbox(key="svorg_one_spot")
    assert spot.options == ["x+4.800 · y-0.700", "x+4.800 · y-0.100", "x+4.800 · y+0.600"]
    assert app.selectbox(key="svorg_one_repeat").options == ["scan 2310334", "scan 2310336"]
    spot.set_value(1).run()  # measured once: no repeat to pick
    assert not [s for s in _ok(app).selectbox if s.key == "svorg_one_repeat"]
    assert app.caption[0].value.startswith("`AY_S5_180SC_DBR_x4.800_y-0.100_")


def test_one_sample_takes_the_explorers_ranges(experiment):
    app = _ok(_page("16_Org_Sample.py", experiment))
    assert _figure(app, "svorg_one_qimg_chart")["layout"]["yaxis"]["scaleanchor"] == "x"
    app.number_input(key="svorg_one_qimg_x_lo").set_value(0.5)
    app.number_input(key="svorg_one_qimg_x_hi").set_value(1.5)
    app.number_input(key="svorg_one_qphi_phi_lo").set_value(0.0)
    app.number_input(key="svorg_one_qphi_phi_hi").set_value(90.0)
    app.number_input(key="svorg_one_iq_I_lo").set_value(2.0)
    app.number_input(key="svorg_one_iq_I_hi").set_value(200.0)
    app.selectbox(key="svorg_one_aspect").set_value("Auto")
    app.checkbox(key="svorg_one_logx").check().run()
    _ok(app)
    qimg = _figure(app, "svorg_one_qimg_chart")["layout"]
    assert qimg["xaxis"]["range"] == [0.5, 1.5] and "scaleanchor" not in qimg["yaxis"]
    assert _figure(app, "svorg_one_qphi_chart")["layout"]["yaxis"]["range"] == [0.0, 90.0]
    iq = _figure(app, "svorg_one_iq_chart")["layout"]
    assert iq["xaxis"]["type"] == "log"
    assert iq["yaxis"]["range"] == pytest.approx([np.log10(2.0), np.log10(200.0)])

    _button(app, "Clear back to auto").click().run()
    _ok(app)
    assert app.number_input(key="svorg_one_qimg_x_lo").value is None
    _button(app, "Fit to this frame").click().run()
    assert _ok(app).number_input(key="svorg_one_iq_q_lo").value == pytest.approx(0.05)


def test_one_sample_cleans_its_maps_and_saves_what_it_shows(experiment):
    app = _ok(_page("16_Org_Sample.py", experiment))
    # Hot pixels are on by default, as on the explorers: the curve that
    # answers to them is re-integrated from the q–φ map, beside the reduction's.
    names = [t["name"] for t in _figure(app, "svorg_one_iq_chart")["data"]]
    assert names == ["I(q) · reduction", "I(q) · re-integrated − hot pixels (per frame)"]

    app.session_state["svorg_one_maskset"] = MaskSet(
        "ring", [MaskRegion("ring", space="qphi", coords=(1.3, 1.5))]
    )
    app.run()
    names = [t["name"] for t in _figure(_ok(app), "svorg_one_iq_chart")["data"]]
    assert names[1].endswith("hot pixels (per frame), 1 masked region(s)")

    (written,) = _save(app, "svorg_one", "q–φ", "Displayed array", "npz")
    assert written.parent.relative_to(os.environ["PYSCATTVIZ_OUTPUT_DIR"]) == Path(
        "Org_Sample", "demo_run"
    )
    with np.load(written) as saved:
        ring = (saved["q"] >= 1.3) & (saved["q"] <= 1.5)
        assert np.isnan(saved["qphi"][:, ring]).all()
        assert np.isfinite(saved["qphi"][:, ~ring]).all()


def test_one_sample_cuts_its_maps(experiment):
    app = _ok(_page("16_Org_Sample.py", experiment))
    assert app.selectbox(key="svorg_one_cut_source").value == "q-image (qx–qz)"
    app.number_input(key="svorg_one_cut_width_qz").set_value(0.2)
    app.text_input(key="svorg_one_cut_centers_qz").set_value("1.0").run()
    shapes = _figure(_ok(app), "svorg_one_qimg_chart")["layout"]["shapes"]
    assert [(b["y0"], b["y1"]) for b in shapes] == [pytest.approx((0.9, 1.1))]
    assert [t["name"] for t in _figure(app, "svorg_one_cut_chart")["data"]] == ["qz=1"]

    app.selectbox(key="svorg_one_cut_source").set_value("q–φ map").run()
    app.selectbox(key="svorg_one_cut_dir_qphi").set_value("φ-cut  (I vs q, fixed φ band)").run()
    app.number_input(key="svorg_one_cut_width_φ").set_value(20.0)
    app.text_input(key="svorg_one_cut_centers_φ").set_value("0, 90").run()
    _ok(app)
    shapes = _figure(app, "svorg_one_qphi_chart")["layout"]["shapes"]
    assert [(b["y0"], b["y1"]) for b in shapes] == [(-10.0, 10.0), (80.0, 100.0)]
    assert "shapes" not in _figure(app, "svorg_one_qimg_chart")["layout"]
    cuts = _figure(app, "svorg_one_cut_chart")
    assert [t["name"] for t in cuts["data"]] == ["φ=0", "φ=90"]
    assert cuts["layout"]["xaxis"]["title"]["text"] == "q (Å⁻¹)"

    (written,) = _save(app, "svorg_one", "Line-cuts", "Plotted data (table)", "csv")
    assert written.read_text().splitlines()[0] == "q (Å⁻¹),I[φ=0],I[φ=90]"


def test_one_sample_draws_regions_for_the_mask(experiment):
    app = _ok(_page("16_Org_Sample.py", experiment))
    app.checkbox(key="svorg_one_mask_draw").check().run()
    assert _figure(_ok(app), "svorg_one_qphi_chart")["layout"]["dragmode"] == "select"
    assert _figure(app, "svorg_one_qimg_chart")["data"][-1]["name"] == "select grid"


def test_compare_and_its_peak(experiment):
    app = _ok(_page("17_Org_Compare.py", experiment))
    app.selectbox(key="svorg_cmp_folder").set_value("1_Static").run()
    _ok(app)
    chosen = next(m for m in app.multiselect if m.label.startswith("Samples"))
    # One sample to start with — the one measured last — not every one.
    assert chosen.value == ["film_A10"]
    chosen.set_value(["film_A1", "film_A10"]).run()
    _ok(app)
    assert len(_charts(app)) == 2  # the overlay (the map is the other tab) and the peak
    app.button_group(key="svorg_cmp_shown").set_value(["Map"]).run()
    assert _figure(_ok(app), "svorg_cmp_map_chart")["data"][0]["type"] == "heatmap"
    app.button_group(key="svorg_cmp_shown").set_value(["Overlay"]).run()
    _ok(app)
    assert {"svorg_cmp_plo", "svorg_cmp_phi"} <= set(app.session_state.filtered_state)
    (written,) = _save(app, "svorg_cmp", "Peak", "Plotted data (table)", "csv")
    assert written.parent.parent.name == "Org_Compare"
    assert written.name.startswith("1_Static_waxs_temp_th0.1")
    assert written.read_text().startswith("sample,")


def test_compare_picks_curves_of_each_sample(experiment):
    """Choose samples, then any curves of each: all of them on one plot."""
    app = _ok(_page("17_Org_Compare.py", experiment))
    app.selectbox(key="svorg_cmp_folder").set_value("2_Humidity").run()
    app.button_group(key="svorg_cmp_view").set_value(["Pick curves per sample"]).run()
    _ok(app)
    samples = next(m for m in app.multiselect if m.key.startswith("svorg_pick_samples_"))
    names = samples.options
    assert len(samples.value) == 1  # the run measured last
    samples.set_value(names).run()
    _ok(app)
    pickers = [m for m in app.multiselect if m.key.startswith("svorg_pick_curves_")]
    assert len(pickers) == len(names)
    assert all(len(p.value) == 1 for p in pickers)  # each sample's newest curve
    # Three evenly spaced curves of the first run, its first and last among them.
    first = pickers[0]
    app.number_input(key=f"{first.key}__n").set_value(3).run()
    next(b for b in app.button if b.key == f"{first.key}__even").click().run()
    _ok(app)
    chosen = app.multiselect(key=first.key)
    assert chosen.indices[0] == 0 and chosen.indices[-1] == len(first.options) - 1
    assert len(chosen.value) == 3
    figure = _figure(app, "svorg_pick_overlay_chart")
    assert len(figure["data"]) == 3 + len(names) - 1
    # Leave for another page and come back: the same tab, samples and curves.
    kept = dict(app.session_state.filtered_state)
    assert kept["svorg_cmp_view"] == ["Pick curves per sample"]


@needs_pydataorg
def test_compare_samples_across_orgs(tmp_path):
    """The open org's samples beside another org's — a CMS experiment and a
    folder of copied I(q) files — on one plot, one detector for both."""
    run = make_experiment(tmp_path / "2026-1" / "pass-000001" / "experiments")
    mine = store.create_org(store.suggest_store(run), run)
    copied = make_copied(tmp_path / "2026-3" / "pass-000003")
    other = store.create_org(store.suggest_store(copied), copied, name="Copied run")
    app = AppTest.from_file(str(PAGES / "17_Org_Compare.py"), default_timeout=30)
    app.session_state["svorg_source"] = {"layout": "cms", "root": str(run), "options": {}}
    app.session_state["svorg_org"] = mine
    _ok(app.run())
    app.button_group(key="svorg_cmp_view").set_value(["Across orgs"]).run()
    orgs = _ok(app).multiselect(key="svorg_across_orgs")
    assert orgs.value == ["(the open org)"]
    assert orgs.options[1:] == ["Copied run"]  # shown by name
    orgs.set_value(["(the open org)", str(Path(other.path).resolve())]).run()
    detector = _ok(app).radio(key="svorg_across_det")
    assert "maxs" in detector.options and "saxs" in detector.options
    detector.set_value("maxs").run()
    samples = next(m for m in _ok(app).multiselect if m.key.startswith("svorg_across_samples_"))
    # The org's short name: `demo_run`, not `demo_run · 2026-1 · pass-000001`.
    wanted = ["demo_run ▸ film_C_humid_70C", "Copied run ▸ SY2_BW1_TCP_3_R0"]
    assert set(wanted) <= set(samples.options)
    samples.set_value(wanted).run()
    _ok(app)
    figure = _figure(app, "svorg_across_overlay_chart")
    assert len(figure["data"]) == 2
    assert [t["name"].split(" · ")[0] for t in figure["data"]] == wanted
    assert app.session_state["svorg_across_orgs"][1] == str(Path(other.path).resolve())


def test_in_situ_run_against_rh(experiment):
    app = _ok(_page("18_Org_In_situ.py", experiment))
    app.selectbox(key="svorg_run_folder").set_value("2_Humidity").run()
    app.selectbox(key="svorg_run_sample").set_value("film_C_humid_70C").run()
    app.selectbox(key="svorg_run_axis").set_value("RH").run()
    _ok(app)
    assert len(_charts(app)) == 5
    app.toggle(key="svorg_run_show_qimg").set_value(True).run()
    assert len(_charts(_ok(app))) == 6
    app.slider(key="svorg_run_frame").set_value(0).run()
    app.selectbox(key="svorg_run_folder").set_value("3_spincoating").run()
    assert _ok(app).slider(key="svorg_run_frame").value == 4  # another run: its last
    assert any(c.value.startswith("5 reduced frames · frame 0–4") for c in _ok(app).caption)
    (written,) = _save(app, "svorg_run", "Waterfall", "Figure", "html")
    assert written.parent.parent.name == "Org_In-situ" and written.name.startswith("spin_D")


def test_look_at_a_folder_without_an_org(experiment):
    app = AppTest.from_file(str(PAGES / "14_Org.py"), default_timeout=20)
    app.session_state["pyscattviz_active_root"] = str(experiment)
    _ok(app.run())
    assert app.selectbox(key="svorg_make_layout").value == "cms"
    assert {m.label: m.value for m in app.metric}["samples"] == "5"
    _button(app, "Look at it without keeping an org").click().run()
    _ok(app)
    assert app.session_state["svorg_source"]["root"] == str(experiment.resolve())
    assert "svorg_org" not in app.session_state


def test_a_proposal_folder_offers_its_experiments(tmp_path):
    run = make_experiment(tmp_path / "2026-1" / "pass-000001" / "experiments")
    app = AppTest.from_file(str(PAGES / "14_Org.py"), default_timeout=20)
    app.session_state["pyscattviz_active_root"] = str(run.parent.parent)
    _ok(app.run())
    assert app.selectbox(key="svorg_make_experiment").value == "demo_run"
    assert app.selectbox(key="svorg_make_layout").value == "cms"
    assert app.text_input(key="svorg_make_name").value == "demo_run · 2026-1 · pass-000001"
    assert app.text_input(key="svorg_make_store").value == str(
        run.parent.parent / "Org" / "demo_run.json"
    )
    assert {m.label: m.value for m in app.metric}["samples"] == "5"


# ---------------------------------------------------------------------------
# An org
# ---------------------------------------------------------------------------


@needs_pydataorg
def test_build_an_org_then_open_it_with_the_launcher(experiment, tmp_path, monkeypatch):
    where = tmp_path / "Org" / "demo.json"
    app = AppTest.from_file(str(PAGES / "14_Org.py"), default_timeout=30)
    app.session_state["pyscattviz_active_root"] = str(experiment)
    _ok(app.run())
    app.text_input(key="svorg_make_store").set_value(str(where)).run()
    _button(app, "Build the org").click().run()
    _ok(app)
    saved = json.loads(where.read_text())
    assert len(saved["samples"]) == 5
    assert saved["project"]["extensions"]["pyscattviz"]["source"]["layout"] == "cms"

    # `pyscattviz --org PATH`: the pages open on it.
    monkeypatch.setenv(store.ORG_ENV, str(where.parent))
    app = _ok(_page("15_Org_Overview.py"))
    assert app.session_state["svorg_org"].path == where
    assert {m.label: m.value for m in app.metric}["reduced (I(q))"] == "14"

    # Samples selected in the org are where Compare starts.
    org = store.open_org(where)
    org.select(["film_A10"])
    app = AppTest.from_file(str(PAGES / "17_Org_Compare.py"), default_timeout=20)
    app.session_state["svorg_source"] = {"layout": "cms", "root": str(experiment), "options": {}}
    app.session_state["svorg_org"] = org
    _ok(app.run())
    app.selectbox(key="svorg_cmp_folder").set_value("1_Static").run()
    chosen = next(m for m in _ok(app).multiselect if m.label.startswith("Samples"))
    assert chosen.value == ["film_A10"]


@needs_pydataorg
def test_an_org_measured_since_is_updated_in_one_click(tmp_path):
    run = make_experiment(tmp_path / "2026-1" / "pass-000001" / "experiments")
    where = store.suggest_store(run)
    store.create_org(where, run)
    write_products(
        run / "2_Humidity" / "maxs" / "analysis",
        "film_C_humid_70C_5_250.0s_x+0.000_th+0.100_1.00s_RH60.000_T70.000C_"
        "1002005_000000_maxs.tiff",
        2.0,
    )
    app = _ok(AppTest.from_file(str(PAGES / "14_Org.py"), default_timeout=30).run())
    app.text_input(key="svorg_open_path").set_value(str(where)).run()
    _button(_ok(app), "Open this org").click().run()
    _ok(app)
    assert any(i.value.startswith("1 reduced frames written since") for i in app.info)
    assert store.linked_frames(store.open_org(where, refresh=False)) == 14
    _button(app, "💾 Link new frames and save").click().run()
    _ok(app)
    assert store.linked_frames(store.open_org(where, refresh=False)) == 15
    assert not any(i.value.startswith("1 reduced frames written since") for i in app.info)


# ---------------------------------------------------------------------------
# Ask AI
# ---------------------------------------------------------------------------


def test_ask_answers_from_the_org(experiment, monkeypatch):
    _with_model(
        monkeypatch,
        _stand_in(
            "import sys; text = sys.stdin.read(); "
            "print('5 samples' if '## Samples (5;' in text else 'no idea')"
        ),
    )
    app = _ok(_page("19_Ask_AI.py", experiment))
    app.chat_input[0].set_value("How many samples are there?").run()
    _ok(app)
    history = app.session_state["svorg_ask_history"]
    assert len(history) == 1 and history[0]["answer"]["text"] == "5 samples"
    assert history[0]["about"] == "5 samples, 14 frames"
    assert any(m.value == "5 samples" for m in app.markdown)


def test_ask_is_off_on_a_password_protected_server(experiment, monkeypatch):
    monkeypatch.setenv(ask.PASSWORD_ENV, "secret")
    app = AppTest.from_file(str(PAGES / "19_Ask_AI.py"), default_timeout=20)
    app.session_state["_gp_name"] = "Tester"  # signed in
    app.session_state["svorg_source"] = {"layout": "cms", "root": str(experiment), "options": {}}
    app.run()
    assert not app.chat_input


def test_a_model_proposes_how_to_read_a_folder(experiment, monkeypatch):
    reply = json.dumps(
        {
            "layout": "cms",
            "options": {"folders": ["2_Humidity"]},
            "name": "humidity",
            "why": "experiment folders",
        }
    )
    _with_model(monkeypatch, _stand_in(f"import sys; sys.stdin.read(); print({reply!r})"))
    app = AppTest.from_file(str(PAGES / "14_Org.py"), default_timeout=20)
    app.session_state["pyscattviz_active_root"] = str(experiment)
    _ok(app.run())
    _button(app, "Propose how to read this folder").click().run()
    _button(_ok(app), "Use this proposal").click().run()
    _ok(app)
    assert app.text_input(key="svorg_make_cms_folders").value == "2_Humidity"
    assert app.text_input(key="svorg_make_name").value == "humidity"
    assert {m.label: m.value for m in app.metric}["samples"] == "2"
