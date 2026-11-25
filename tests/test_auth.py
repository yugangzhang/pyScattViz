"""Tests for the sign-in: your name, the optional launch password, who is on."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from pyscattviz.app import gui_presence
from pyscattviz.app.auth import PASSWORD_ENV, page_title, password_matches

APP_DIR = Path(__file__).parents[1] / "src" / "pyscattviz" / "app"
PAGES = [APP_DIR / "Home.py", *sorted((APP_DIR / "pages").glob("[0-9][0-9]_*.py"))]


@pytest.fixture
def signed_in():
    """Nobody is signed in here: these tests sign in themselves."""


def _home():
    return AppTest.from_file(str(APP_DIR / "Home.py"), default_timeout=10).run()


def _who(app) -> str:
    return " ".join(item.value for item in app.sidebar.markdown if "On now" in item.value)


def _sign_in(app, name: str, password: str | None = None):
    app.text_input[0].set_value(name)
    if password is not None:
        app.text_input[1].set_value(password)
    return app.button[0].click().run()


def test_password_comparison_is_exact() -> None:
    assert password_matches("asdf", "asdf")
    assert not password_matches("asd", "asdf")
    assert not password_matches("", "asdf")


def test_a_page_goes_by_its_sidebar_name() -> None:
    assert page_title("/x/pages/08_Quick_Plot.py") == "Quick Plot"
    assert page_title("15_Org_Overview.py") == "Org Overview"
    assert page_title("Home.py") == "Home"


def test_no_password_asks_your_name_only(monkeypatch) -> None:
    monkeypatch.delenv(PASSWORD_ENV, raising=False)
    app = AppTest.from_file(str(APP_DIR / "Home.py"), default_timeout=10).run()

    assert not app.exception
    assert [item.label for item in app.text_input] == ["Your name"]
    assert not app.title

    _sign_in(app, "  ")
    assert any("type your name" in item.value for item in app.error)
    _sign_in(app, "Ann")
    assert not app.exception
    assert [item.value for item in app.title] == ["🔬 pyScattViz"]
    assert "On now (1)" in _who(app) and "Ann" in _who(app)


@pytest.mark.parametrize("page", PAGES, ids=lambda page: page.name)
def test_every_page_is_hidden_until_the_password_is_given(monkeypatch, page) -> None:
    monkeypatch.setenv(PASSWORD_ENV, "asdf")
    app = AppTest.from_file(str(page), default_timeout=10).run()

    assert not app.exception
    assert [item.label for item in app.text_input] == ["Your name", "Password"]
    assert any("🔒 pyScattViz" in item.value for item in app.markdown)
    assert not app.title and not _who(app)


def test_a_wrong_password_is_refused_and_the_right_one_admitted(monkeypatch) -> None:
    monkeypatch.setenv(PASSWORD_ENV, "asdf")
    app = AppTest.from_file(str(APP_DIR / "Home.py"), default_timeout=10).run()

    _sign_in(app, "Ann", "nope")
    assert any("Wrong password" in item.value for item in app.error)
    assert not app.title

    _sign_in(app, "Ann", "asdf")
    assert not app.exception
    assert [item.value for item in app.title] == ["🔬 pyScattViz"]
    assert "Ann" in _who(app)


def test_two_people_are_both_on_and_written_for_the_hub(monkeypatch) -> None:
    monkeypatch.setenv(PASSWORD_ENV, "asdf")
    first = _sign_in(_home(), "Ann", "asdf")
    page = AppTest.from_file(str(APP_DIR / "pages" / "08_Quick_Plot.py"), default_timeout=10)
    second = _sign_in(page.run(), "Bob", "asdf")

    assert not first.exception and not second.exception
    assert "On now (2)" in _who(second)
    assert "Ann" in _who(second) and "**Bob** (you)" in _who(second)
    (written,) = Path(gui_presence.folder()).glob("*.json")
    rows = {row["user"]: row for row in json.loads(written.read_text())}
    assert sorted(rows) == ["Ann", "Bob"]
    assert rows["Ann"]["page"] == "Home" and rows["Bob"]["page"] == "Quick Plot"
    assert rows["Bob"]["app"] == "pyScattViz"
    assert set(rows["Bob"]) >= {"user", "label", "gui", "app", "since", "seen", "page"}


def test_sign_out_asks_again_and_leaves_the_list(monkeypatch) -> None:
    monkeypatch.setenv(PASSWORD_ENV, "asdf")
    app = _sign_in(_home(), "Ann", "asdf")
    assert "Ann" in _who(app)

    app.button(key="_gp_out").click().run()
    assert not app.exception
    assert [item.label for item in app.text_input] == ["Your name", "Password"]
    assert gui_presence.read_all() == {}


def test_signing_in_survives_a_change_of_page(monkeypatch) -> None:
    """keep_widget_state refreshes every key on the next page; the Sign out
    button must be left alone, as every button is."""

    monkeypatch.setenv(PASSWORD_ENV, "asdf")
    app = _sign_in(_home(), "Ann", "asdf")
    app.switch_page("pages/11_Output_Folder.py").run()
    assert not app.exception
    assert not [item for item in app.text_input if item.label == "Your name"]
    assert "**Ann** (you)" in _who(app)


def test_presence_rows_merge_tabs_and_expire(tmp_path) -> None:
    people = gui_presence.Presence("5908", "pyScattViz", tmp_path)
    people.beat("a", " Ann\t Lee ", page="Home", now=1000.0)
    people.beat("b", "Ann Lee", now=1001.0)
    (row,) = gui_presence.read_all(tmp_path, now=1002.0)["5908"]
    assert (row["user"], row["tabs"]) == ("Ann Lee", 2)
    assert gui_presence.read_all(tmp_path, now=1000.0 + gui_presence.STALE_S + 5) == {}
