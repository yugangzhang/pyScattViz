"""Remember each person's settings from one session to the next.

Within a session :func:`~pyscattviz.app.state.keep_widget_state` already keeps
every setting while you move between pages. A session ends, though: a reload,
a second browser tab, a laptop that slept, a dropped VPN, a server restart —
and every folder, sample, tab and colour map was back at its default.

So the settings are also written to a file per person,
``<config dir>/memory/<name>.json`` (``~/.pyscattviz`` or
``$PYSCATTVIZ_CONFIG_DIR``), whenever one changes, and read back the first time
that person signs in to a new session. Only settings are kept — plain values
(text, numbers, true/false, lists of them) — never a table, a figure, a file's
contents or a password, and not the caches listed in :data:`NOT_REMEMBERED`.
``PYSCATTVIZ_MEMORY=off`` turns it off.

A remembered value can be stale: a folder that is gone, a sample from another
experiment, a tab renamed. :func:`guard_widgets` makes every choice widget drop
a value that is no longer one of its options (and every number box clamp one
outside its range) before it is drawn, instead of failing the page.
"""

from __future__ import annotations

import functools
import inspect
import json
import math
import os
import re
import time
from pathlib import Path
from typing import Iterable, Optional

from pyscattviz.app.state import kept_keys

MEMORY_ENV = "PYSCATTVIZ_MEMORY"
#: Session keys of this module (never remembered themselves).
RESTORED = "pyscattviz_memory_restored"
WRITTEN = "pyscattviz_memory_written"

#: Key prefixes never written to the memory: caches and results that are
#: recomputed, settings that have a file of their own, what a page hands to
#: the next, and the state of an open org (it is opened again instead).
NOT_REMEMBERED = {
    "pyscattviz_memory_",
    "pyscattviz_action_keys",
    "pyscattviz_path_mappings",
    "pyscattviz_browser_result",
    "pyscattviz_shell_result",
    "pyscattviz_console_",
    "pyscattviz_search_",
    "pyscattviz_selected_",
    "pyscattviz_selection_",
    "pyscattviz_folder_entries",
    "pyscattviz_output_",
    "pyscattviz_saved_files",
    "svorg_source",
    "svorg_org",
    "svorg_linked",
    "svorg_saved_frames",
    "svorg_auto_opened",
    "svorg_proposal",
    "svorg_make_pending",
    "svorg_ask_",
    "FormSubmitter:",
}
#: A value longer than this (as JSON) is not remembered: a setting is short.
MAX_VALUE_CHARS = 64_000
_UNSAFE = re.compile(r"[^A-Za-z0-9._-]+")


def never_remember(*prefixes: str) -> None:
    """Keep session keys starting with any of *prefixes* out of the memory."""

    NOT_REMEMBERED.update(prefixes)


def enabled() -> bool:
    """Whether settings are remembered between sessions (``PYSCATTVIZ_MEMORY``)."""

    return os.environ.get(MEMORY_ENV, "on").strip().lower() not in {"0", "off", "no", "false"}


def memory_file(name: str, config_root=None) -> Path:
    """The file holding *name*'s settings."""

    from pyscattviz.datasets import config_dir

    base = Path(config_root).expanduser() if config_root else config_dir()
    stem = _UNSAFE.sub("_", str(name).strip()).strip("._") or "anonymous"
    return base / "memory" / f"{stem[:80]}.json"


def _plain(value) -> bool:
    """True for what a setting holds: text, a number, true/false, None, and
    lists or string-keyed dicts of those."""

    if value is None or isinstance(value, (bool, int, str)):
        return True
    if isinstance(value, float):
        return math.isfinite(value)
    if isinstance(value, (list, tuple)):
        return all(_plain(v) for v in value)
    if isinstance(value, dict):
        return all(isinstance(k, str) and _plain(v) for k, v in value.items())
    return False


def snapshot(session_state) -> dict:
    """The settings of *session_state* worth remembering, as plain values."""

    found = {}
    for key in kept_keys(session_state):
        name = str(key)
        if name.startswith("_") or name.endswith("__widget_value"):
            continue  # private, or a widget's mirror (its persistent key is kept)
        if name.startswith(tuple(NOT_REMEMBERED)):
            continue
        try:
            value = session_state[key]
        except (KeyError, AttributeError):
            continue
        if not _plain(value):
            continue
        try:
            text = json.dumps(value)
        except (TypeError, ValueError):
            continue
        if len(text) <= MAX_VALUE_CHARS:
            found[name] = value
    return found


def read(name: str, config_root=None) -> dict:
    """*name*'s remembered settings, or ``{}``."""

    try:
        data = json.loads(memory_file(name, config_root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    state = data.get("state") if isinstance(data, dict) else None
    return state if isinstance(state, dict) else {}


def write(name: str, settings: dict, config_root=None) -> Optional[Path]:
    """Write *settings* as *name*'s memory; None where it cannot be written."""

    target = memory_file(name, config_root)
    payload = {"name": str(name), "saved_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "state": settings}
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_name(f".{target.name}.{os.getpid()}.tmp")
        partial.write_text(json.dumps(payload, indent=1, sort_keys=True), encoding="utf-8")
        os.replace(partial, target)
    except OSError:
        return None
    return target


def restore(session_state, name: str, config_root=None) -> int:
    """Put *name*'s remembered settings into *session_state*, once a session.

    A key the session already holds is left alone. Returns how many were put
    back (0 on every call after the first for the same name)."""

    if not name or session_state.get(RESTORED) == name:
        return 0
    session_state[RESTORED] = name
    restored = 0
    for key, value in read(name, config_root).items():
        if key in session_state or key.startswith("_") or key.startswith(tuple(NOT_REMEMBERED)):
            continue
        try:
            session_state[key] = value
        except Exception:  # noqa: BLE001 - a widget that refuses assignment
            continue
        restored += 1
    return restored


def save(session_state, name: str, config_root=None) -> bool:
    """Write the session's settings as *name*'s memory when they changed."""

    if not name:
        return False
    settings = snapshot(session_state)
    text = json.dumps(settings, sort_keys=True)
    if session_state.get(WRITTEN) == text:
        return False
    if write(name, settings, config_root) is None:
        return False
    session_state[WRITTEN] = text
    return True


def forget(session_state, name: str, config_root=None) -> None:
    """Delete *name*'s memory and put this session's settings back to their
    defaults (the sign-in is kept)."""

    try:
        memory_file(name, config_root).unlink()
    except OSError:
        pass
    for key in list(snapshot(session_state)):
        try:
            del session_state[key]
        except Exception:  # noqa: BLE001 - gone already, or a widget that refuses
            continue
    session_state.pop(WRITTEN, None)


def remember_session(session_state, name: Optional[str], config_root=None) -> None:
    """What every page does once signed in: bring back *name*'s settings on
    the first page of a session, and write them whenever they change."""

    if not name or not enabled():
        return
    restore(session_state, name, config_root)
    save(session_state, name, config_root)


# ---------------------------------------------------------------------------
# Stale values
# ---------------------------------------------------------------------------

#: Widget → how its remembered value is checked.
_CHOICES = {
    "selectbox": "one",
    "radio": "one",
    "select_slider": "range",
    "multiselect": "many",
    "segmented_control": "buttons",
    "pills": "buttons",
    "number_input": "number",
    "slider": "number",
}
_GUARDED = "_pyscattviz_guarded"


def _options(values) -> Optional[list]:
    try:
        from streamlit.dataframe_util import convert_anything_to_list

        return list(convert_anything_to_list(values))
    except Exception:  # noqa: BLE001 - another Streamlit, or not a sequence
        try:
            return list(values)
        except TypeError:
            return None


def _among(value, options: list) -> bool:
    try:
        return value in options
    except Exception:  # noqa: BLE001 - cannot tell: leave the value alone
        return True


def _number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _clamped(value, lo, hi):
    if not _number(value):
        return value
    if _number(lo) and value < lo:
        return type(value)(lo) if isinstance(value, int) and float(lo).is_integer() else lo
    if _number(hi) and value > hi:
        return type(value)(hi) if isinstance(value, int) and float(hi).is_integer() else hi
    return value


def fix_stale_value(session_state, kind: str, arguments: dict) -> None:
    """Before a widget is drawn: drop (or clamp) its remembered value when it
    is not one it can take now. *arguments* are the widget's, by name."""

    key = arguments.get("key")
    if key is None or key not in session_state:
        return
    try:
        value = session_state[key]
    except KeyError:
        return
    if kind == "number":
        lo, hi = arguments.get("min_value"), arguments.get("max_value")
        if isinstance(value, (list, tuple)):
            fixed = type(value)(_clamped(v, lo, hi) for v in value)
        else:
            fixed = _clamped(value, lo, hi)
        if fixed != value:
            session_state[key] = fixed
        return
    if arguments.get("accept_new_options"):
        return  # a typed value is a value
    options = _options(arguments.get("options", ()))
    if options is None:
        return
    many = kind == "many" or (kind == "buttons" and arguments.get("selection_mode") == "multi")
    if many:
        if isinstance(value, (list, tuple)):
            kept = [v for v in value if _among(v, options)]
            if len(kept) != len(value):
                session_state[key] = kept
        return
    if value is None:
        return
    if kind == "range" and isinstance(value, (list, tuple)):
        if all(_among(v, options) for v in value):
            return
    elif _among(value, options):
        return
    del session_state[key]


def _guarded(function, kind: str):
    signature = inspect.signature(function)

    @functools.wraps(function)
    def widget(self, *args, **kwargs):
        try:
            import streamlit as st

            arguments = signature.bind_partial(self, *args, **kwargs).arguments
            fix_stale_value(st.session_state, kind, arguments)
        except Exception:  # noqa: BLE001 - never stop a widget from being drawn
            pass
        return function(self, *args, **kwargs)

    setattr(widget, _GUARDED, True)
    return widget


def guard_widgets(names: Iterable[str] = tuple(_CHOICES)) -> int:
    """Make Streamlit's choice widgets and number boxes tolerate a stale
    remembered value (:func:`fix_stale_value`). Safe to call on every page;
    returns how many widgets it guarded this time."""

    try:
        import streamlit as st
        from streamlit.delta_generator import DeltaGenerator
    except ImportError:  # pragma: no cover
        return 0
    guarded = 0
    main = getattr(st, "_main", None)
    for name in names:
        original = getattr(DeltaGenerator, name, None)
        if original is None or getattr(original, _GUARDED, False):
            continue
        setattr(DeltaGenerator, name, _guarded(original, _CHOICES[name]))
        if main is not None and hasattr(st, name):
            setattr(st, name, getattr(main, name))
        guarded += 1
    return guarded


__all__ = [
    "MEMORY_ENV",
    "NOT_REMEMBERED",
    "never_remember",
    "enabled",
    "memory_file",
    "snapshot",
    "read",
    "write",
    "restore",
    "save",
    "forget",
    "remember_session",
    "fix_stale_value",
    "guard_widgets",
]
