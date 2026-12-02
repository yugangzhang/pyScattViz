"""Your name, and an optional password, in front of every page.

On a laptop nothing else can reach the server, so there is nothing to protect
and no password is asked for. On a shared beamline workstation anybody logged
in to the same machine can open ``localhost:<port>``, and with ``--address
0.0.0.0`` anybody on the network can, so the launcher can set a password:

    ./run 5649 secret            # or: pyscattviz --port 5649 --password secret

The launcher hands it to Streamlit through ``PYSCATTVIZ_PASSWORD`` rather than
on the command line, so it never appears in ``ps`` for the server process.

Signing in also says who you are: the form asks for your name (and only that
when no password is set), and the sidebar of every page lists who else is on
this server, "👥 On now", with a Sign out button (:mod:`.gui_presence`, the
convention every GUI behind the GUI hub follows). A sign-in survives a page
reload through a cookie tied to the password.

Once signed in, your settings follow you from one session to the next: they
are remembered under your name (:mod:`.memory`).
"""

from __future__ import annotations

import hmac
import os
import re
import sys
from pathlib import Path

import streamlit as st

from pyscattviz.app import gui_presence, memory
from pyscattviz.app.state import register_widget_suffix

PASSWORD_ENV = "PYSCATTVIZ_PASSWORD"
APP = "pyScattViz"

# The sign-in's submit button and the Sign out button refuse keep_widget_state's
# reassignment, as every button does.
register_widget_suffix("_gp_signin-Sign in")
register_widget_suffix("_gp_out")


def configured_password() -> str:
    """The password this server was started with, or ``""`` for none."""

    return os.environ.get(PASSWORD_ENV, "")


def password_matches(attempt: str, password: str) -> bool:
    """Compare in constant time, so the answer's timing gives nothing away."""

    return hmac.compare_digest(str(attempt).encode("utf-8"), str(password).encode("utf-8"))


def page_title(script: str) -> str:
    """The name a page goes by in the sidebar: ``08_Quick_Plot.py`` is *Quick Plot*."""

    return re.sub(r"^\d+_", "", Path(script).stem).replace("_", " ")


def require_password(page: str = "") -> None:
    """Stop the page here until this browser has signed in, then list who is on.

    Call it straight after ``keep_widget_state`` on every page. It asks for
    your name and the password (the name only when no password is set); one
    sign-in covers every page, and a reload keeps it. *page* is the page's name
    in the list of who is on; by default the calling page's.
    """

    # A remembered value no longer among a picker's options is dropped, not fatal.
    memory.guard_widgets()
    gui_presence.signin(APP, configured_password(), title="🔒 pyScattViz")
    # Your settings from your last session come back on the first page you open,
    # and are written down whenever one changes (memory.py).
    memory.remember_session(st.session_state, gui_presence.me())
    if not page:
        page = page_title(sys._getframe(1).f_globals.get("__file__") or "Home")
    gui_presence.who_is_on(APP, page=page)
