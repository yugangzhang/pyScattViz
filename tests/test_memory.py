"""Settings come back in a new session, and a stale one never breaks a page.

Within a session every setting survives a page change (test_state_persistence).
A reload, a second tab, a dropped connection or a server restart starts a new
session: the settings are then read back from the person's memory file.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import open_tab
from org_experiment import make_experiment
from streamlit.testing.v1 import AppTest

from pyscattviz.app import memory
from pyscattviz.app.state import action_key

PAGES = Path(__file__).parents[1] / "src" / "pyscattviz" / "app" / "pages"


@pytest.fixture
def remembering(monkeypatch):
    monkeypatch.setenv("PYSCATTVIZ_MEMORY", "on")


# ---------------------------------------------------------------------------
# What is remembered
# ---------------------------------------------------------------------------


def test_only_settings_are_remembered():
    state = {
        "qp_tab": ["🌊 Stacked map"],
        "svorg_cmp_logx": True,
        "svorg_cmp_nlo": 0.5,
        "fs_query": "AgBH",
        "pyscattviz_dataset_paths": ["/a", "/b"],
        "svorg_reopen": {"org": "/p/Org/x.json"},
        "_gp_name": "Tester",  # the sign-in: private
        "_pyscattviz_file_root": "/x",  # a widget's disposable twin
        "pyscattviz_file_root__widget_value": "/x",
        "pyscattviz_browser_result": {"rows": []},  # a cache
        "svorg_source": {"root": "/r"},  # the open org: opened again instead
        "huge": "x" * (memory.MAX_VALUE_CHARS + 1),
        "table": object(),
        "nan": float("nan"),
        "save_btn": False,
    }
    action_key(state, "save_btn")
    assert set(memory.snapshot(state)) == {
        "qp_tab",
        "svorg_cmp_logx",
        "svorg_cmp_nlo",
        "fs_query",
        "pyscattviz_dataset_paths",
        "svorg_reopen",
    }


def test_settings_are_written_and_read_back_once(tmp_path):
    first = {"fs_query": "AgBH", "svorg_cmp_logx": False}
    assert memory.save(first, "Ann Lee", tmp_path)
    assert not memory.save(first, "Ann Lee", tmp_path)  # unchanged: not written again
    written = memory.memory_file("Ann Lee", tmp_path)
    assert written.name == "Ann_Lee.json"
    assert json.loads(written.read_text())["state"] == {"fs_query": "AgBH", "svorg_cmp_logx": False}

    fresh = {"svorg_cmp_logx": True}  # what the new session already holds is kept
    assert memory.restore(fresh, "Ann Lee", tmp_path) == 1
    assert fresh["fs_query"] == "AgBH" and fresh["svorg_cmp_logx"] is True
    fresh["fs_query"] = "changed"
    assert memory.restore(fresh, "Ann Lee", tmp_path) == 0  # once a session
    assert fresh["fs_query"] == "changed"
    assert memory.read("Somebody else", tmp_path) == {}


def test_forgetting_deletes_the_file_and_the_settings(tmp_path):
    state = {"fs_query": "AgBH", "_gp_name": "Ann"}
    memory.save(state, "Ann", tmp_path)
    memory.forget(state, "Ann", tmp_path)
    assert not memory.memory_file("Ann", tmp_path).exists()
    assert state == {"_gp_name": "Ann"}  # still signed in


def test_memory_can_be_turned_off(monkeypatch, tmp_path):
    monkeypatch.setenv("PYSCATTVIZ_MEMORY", "off")
    state = {"fs_query": "AgBH"}
    memory.remember_session(state, "Ann", tmp_path)
    assert not memory.memory_file("Ann", tmp_path).exists()


# ---------------------------------------------------------------------------
# Stale values
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "kind, arguments, before, after",
    [
        ("one", {"options": ["a", "b"]}, "gone", None),
        ("one", {"options": ["a", "b"]}, "b", "b"),
        ("one", {"options": ["a", "b"]}, None, None),  # "nothing chosen" is a choice
        ("one", {"options": ["a"], "accept_new_options": True}, "typed", "typed"),
        ("many", {"options": ["a", "b"]}, ["b", "gone"], ["b"]),
        ("range", {"options": [1, 2, 3]}, (1, 3), (1, 3)),
        ("range", {"options": [1, 2, 3]}, (1, 9), None),
        ("buttons", {"options": ["A", "B"], "selection_mode": "multi"}, ["B", "C"], ["B"]),
        ("buttons", {"options": ["A", "B"]}, "C", None),
        ("number", {"min_value": 1, "max_value": 5}, 9, 5),
        ("number", {"min_value": 1, "max_value": 5}, 0, 1),
        ("number", {"min_value": 0.0, "max_value": 1.0}, (-1.0, 0.5), (0.0, 0.5)),
    ],
)
def test_a_stale_value_is_dropped_or_clamped(kind, arguments, before, after):
    state = {"k": before}
    memory.fix_stale_value(state, kind, {"key": "k", **arguments})
    assert state.get("k") == after


def test_a_page_with_a_stale_choice_still_draws(tmp_path):
    script = tmp_path / "page.py"
    script.write_text(
        "import streamlit as st\n"
        "from pyscattviz.app import memory\n"
        "memory.guard_widgets()\n"
        "st.session_state.setdefault('r', 'gone')\n"
        "st.session_state.setdefault('s', 'gone')\n"
        "st.session_state.setdefault('n', 99)\n"
        "st.write(st.radio('r', ['a', 'b'], key='r'))\n"
        "st.write(st.sidebar.selectbox('s', ['a', 'b'], key='s'))\n"
        "st.write(st.columns(2)[0].number_input('n', 0, 10, key='n'))\n"
    )
    app = AppTest.from_file(str(script)).run()
    assert not app.exception, [e.message for e in app.exception]
    assert [m.value for m in app.markdown] == ["a", "a", "`10`"]


# ---------------------------------------------------------------------------
# A new session
# ---------------------------------------------------------------------------


def test_a_new_session_opens_on_the_tab_and_settings_left(remembering, tmp_path):
    curves = tmp_path / "curves"
    curves.mkdir()
    for k in range(3):
        (curves / f"c{k}.csv").write_text("q,I\n0.1,1\n0.2,2\n")
    first = AppTest.from_file(str(PAGES / "08_Quick_Plot.py"), default_timeout=60)
    first.session_state["pyscattviz_dataset_paths"] = [str(curves)]
    first.run()
    open_tab(first, "qp_tab", "📋 File list")
    assert not first.exception

    # A reload: a new session, nothing in it but the sign-in.
    second = AppTest.from_file(str(PAGES / "08_Quick_Plot.py"), default_timeout=60).run()
    assert not second.exception
    assert second.session_state["qp_tab"] == ["📋 File list"]
    assert second.session_state["pyscattviz_dataset_paths"] == [str(curves)]


def test_a_new_session_opens_the_folder_left_open(remembering, tmp_path):
    experiment = make_experiment(tmp_path)
    org = AppTest.from_file(str(PAGES / "14_Org.py"), default_timeout=30)
    org.session_state["pyscattviz_active_root"] = str(experiment)
    org.run()
    next(b for b in org.button if b.label == "Look at it without keeping an org").click().run()
    assert not org.exception
    assert org.session_state["svorg_reopen"]["folder"]["root"] == str(experiment.resolve())

    compare = AppTest.from_file(str(PAGES / "17_Org_Compare.py"), default_timeout=30).run()
    assert not compare.exception
    assert compare.session_state["svorg_source"]["root"] == str(experiment.resolve())
    assert compare.selectbox(key="svorg_cmp_folder").value


def test_a_new_session_scans_the_remembered_folder_again(remembering, tmp_path):
    from test_sample_compare import _proposal

    analysis = _proposal(tmp_path) / "experiments" / "SY_flow" / "saxs" / "analysis"
    first = AppTest.from_file(str(PAGES / "03_File_Selection.py"), default_timeout=30)
    first.session_state["pyscattviz_file_root"] = str(analysis)
    first.run()
    next(b for b in first.button if b.label == "Scan filenames").click().run()
    open_tab(first, "fs_view", "Compare samples")
    assert not first.exception

    second = AppTest.from_file(str(PAGES / "03_File_Selection.py"), default_timeout=30).run()
    assert not second.exception
    assert any("Selected 5 frame" in s.value for s in second.success)  # no click needed
    assert second.session_state["fs_view"] == ["Compare samples"]
    assert any(m.key.startswith("fs_cmp_samples_") for m in second.multiselect)
