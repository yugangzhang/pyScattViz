"""Helpers every page test needs now that nothing opens by itself.

Naming a folder reads filenames and stops there: the explorers open on no frame,
Quick Plot and Publication Plot open on no file. That is the behaviour under
test, so a test that wants a panel has to ask for one exactly as a user does —
by choosing from the picker and letting the page rerun.
"""

from __future__ import annotations

import pytest

#: Variables of the user's shell that would change what a page does: an org
#: opened at start, a password, Ask AI turned on and its models.
_USER_ENV = (
    "PYSCATTVIZ_ORG",
    "PYSCATTVIZ_ORGS",
    "PYSCATTVIZ_PASSWORD",
    "PYSCATTVIZ_ASK",
    "PYSCATTVIZ_AI_DEFAULT",
    "PYSCATTVIZ_AI_MODEL",
)


@pytest.fixture(autouse=True)
def isolated_settings(tmp_path_factory, monkeypatch):
    """Keep every test out of the developer's own settings.

    Without this a page reads ``~/.pyscattviz/settings.json`` and writes its
    figures to the output root kept there, which fails wherever that folder
    cannot be written. Settings, saved folders, collections and orgs go to an
    empty folder instead, figures to another, and Ask AI reads no
    ``ask.json``. A test that needs one of these elsewhere sets it again.
    """

    monkeypatch.setenv("PYSCATTVIZ_CONFIG_DIR", str(tmp_path_factory.mktemp("pyscattviz_config")))
    monkeypatch.setenv("PYSCATTVIZ_OUTPUT_DIR", str(tmp_path_factory.mktemp("pyscattviz_output")))
    monkeypatch.setenv(
        "PYSCATTVIZ_ASK_CONFIG", str(tmp_path_factory.mktemp("pyscattviz_ask") / "ask.json")
    )
    # Who is on a page goes to an empty folder, never to the GUI hub's.
    monkeypatch.setenv("GUIHUB_PRESENCE", str(tmp_path_factory.mktemp("presence")))
    # Each AppTest is a fresh session: nothing remembered from the one before
    # (test_memory.py turns the memory on where it is under test).
    monkeypatch.setenv("PYSCATTVIZ_MEMORY", "off")
    for name in _USER_ENV:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(autouse=True)
def signed_in(monkeypatch):
    """Every page opens signed in, as "Tester": the sign-in has its own tests
    (test_auth.py, which turns this off)."""

    from pyscattviz.app import gui_presence

    monkeypatch.setattr(gui_presence, "me", lambda: "Tester")


def open_frame(app, index: int = 0, key: str | None = None):
    """Choose a frame on an explorer page and rerun it. Returns the stem."""

    picker = next(
        item
        for item in app.selectbox
        if item.key == key or (key is None and str(item.key).endswith("_frame"))
    )
    stem = picker.options[index]
    picker.set_value(stem).run()
    return stem


def choose_files(app, key: str, count: int = 1, options=None):
    """Tick the first ``count`` entries of a file multiselect and rerun."""

    picker = next(item for item in app.multiselect if item.key == key)
    chosen = list(options if options is not None else picker.options)[:count]
    picker.set_value(chosen).run()
    return chosen


def choose_file(app, key: str, index: int = 0):
    """Choose one entry of a file selectbox and rerun."""

    picker = next(item for item in app.selectbox if item.key == key)
    value = picker.options[index]
    picker.set_value(value).run()
    return value


def open_tab(app, key: str, label: str, run: bool = True):
    """Open the tab *label* of a page's tab row (``remembered_tabs``), as a
    click does — only the open tab's panels are drawn — and rerun."""

    try:
        app.button_group(key=key).set_value([label])
    except KeyError:  # not drawn yet: as if it had been opened last time
        app.session_state[key] = [label]
    return app.run() if run else app
