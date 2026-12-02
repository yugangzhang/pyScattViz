"""Tabs that remember which one is open.

``st.tabs`` keeps no state: leave a page and come back, and it is on its first
tab again, whatever you were doing on the third. It also runs every tab's code
on every rerun, drawn or not. :func:`remembered_tabs` is a row of tab buttons
(a keyed ``st.segmented_control``) instead: its choice is a widget value, so it
survives a page change like every other setting (``keep_widget_state``) and
comes back in a new session (:mod:`pyscattviz.app.memory`), and only the open
tab's code runs::

    tab = remembered_tabs(["1D", "2D"], key="qp_tab")
    if tab == "1D":
        ...
    elif tab == "2D":
        ...

The control is a multi-selection kept to one: clicking a tab opens it and
closes the one that was open, and clicking the open tab leaves it open. (A
single-selection control would do the same in a browser, but Streamlit's
AppTest cannot drive one — it reads its value as a list — so the pages could
not be tested.)
"""

from __future__ import annotations

from typing import List, Optional, Sequence

import streamlit as st


def _last_key(key: str) -> str:
    return f"{key}__open"


def _labels_in(value) -> List:
    if isinstance(value, (list, tuple)):
        return list(value)
    return [] if value is None else [value]


def _keep_one_open(key: str) -> None:
    """After a click: the tab just clicked is open, and only it."""

    state = st.session_state
    before = state.get(_last_key(key))
    chosen = _labels_in(state.get(key))
    clicked = [label for label in chosen if label != before]
    now = clicked[-1] if clicked else before
    state[key] = [now] if now is not None else []
    state[_last_key(key)] = now


def open_tab(labels: Sequence[str], key: str, default: Optional[str] = None) -> str:
    """The tab of *labels* open under *key* (no widget is drawn)."""

    labels = list(labels)
    for value in _labels_in(st.session_state.get(key)) + [st.session_state.get(_last_key(key))]:
        if value in labels:
            return value
    return default if default in labels else labels[0]


def remembered_tabs(
    labels: Sequence[str],
    key: str,
    *,
    default: Optional[str] = None,
    help: Optional[str] = None,
) -> str:
    """Draw a row of tabs and return the open one's label.

    It opens on *default* (the first tab when not given) the first time, and on
    the tab last opened after that — after a rerun, a visit to another page, or
    a restored session. A tab that no longer exists falls back to *default*.
    """

    labels = list(labels)
    if not labels:
        raise ValueError("remembered_tabs needs at least one label")
    current = open_tab(labels, key, default)
    if key in st.session_state and _labels_in(st.session_state[key]) != [current]:
        st.session_state[key] = [current]
    st.session_state[_last_key(key)] = current
    st.segmented_control(
        "Tab",
        labels,
        selection_mode="multi",
        default=None if key in st.session_state else [current],
        key=key,
        on_change=_keep_one_open,
        args=(key,),
        label_visibility="collapsed",
        help=help,
    )
    return current


__all__ = ["open_tab", "remembered_tabs"]
