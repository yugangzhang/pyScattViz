"""Compare samples curve by curve: choose the samples, then the curves of each.

The other comparison (*Org Compare*, first tab) takes one curve per sample —
the newest frame, or the mean. Here every sample offers all its I(q) frames
and you pick the ones you want: the start and the end of two in-situ runs,
one spot of a static sample against three of another, a reference beside
them. Everything picked is drawn on one plot.

It works on a frame table (:data:`pyscattviz.org.cms.FRAME_COLUMNS`; at
least ``sample``, ``stem`` and ``cir``), so the Org pages and *File
Selection* share it: an org's frames, the frames of several orgs
(:func:`across`), or the names of the files found in a folder
(:func:`frames_from_files`).

Widget keys start with the caller's *key*. Every pick is a widget value, so
it is kept when you go to another page and come back.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
import streamlit as st

from pyscattviz.app.state import action_key, coerce_choices
from pyscattviz.org import cms, layouts

# ---------------------------------------------------------------------------
# Tables (no Streamlit)
# ---------------------------------------------------------------------------


def frames_from_files(stems: Sequence[str], paths: Sequence[str], **columns) -> pd.DataFrame:
    """A frame table of reduced files, from their names: what each name
    says (:func:`pyscattviz.org.layouts.parse_name` — sample, kind, spot,
    angle, scan, time …) with the file as ``cir``. *columns* are added as
    they are (``folder=…``, ``det_folder=…``)."""
    rows = []
    for stem, path in zip(stems, paths):
        if not isinstance(path, str) or not path:
            continue
        row = dict(layouts.parse_name(str(stem)))
        row.pop("matched", None)
        row["stem"] = str(stem)
        row["cir"] = path
        rows.append(row)
    table = pd.DataFrame(rows)
    for name in cms.FRAME_COLUMNS:
        if name not in table:
            table[name] = None
    for name, value in columns.items():
        table[name] = value
    return table


#: Between an org's name and its sample's, in a sample compared across orgs.
ACROSS_SEP = " ▸ "


def across(parts: Sequence[Tuple[str, pd.DataFrame]]) -> pd.DataFrame:
    """The frames of several orgs as one table, to compare their samples:
    *parts* are ``(org name, frames)``. Each sample is named
    ``<org> ▸ <sample>`` — ``<org> ▸ <folder> ▸ <sample>`` where one org has
    it in more than one folder — and the org is in ``org``. Two orgs of one
    name are told apart as ``<name> (2)``."""
    tables, seen = [], {}
    for name, frames in parts:
        if frames is None or frames.empty:
            continue
        seen[name] = seen.get(name, 0) + 1
        label = name if seen[name] == 1 else f"{name} ({seen[name]})"
        table = frames.copy()
        places = table.groupby("sample")["folder"].nunique()
        twice = set(places[places > 1].index)
        table["sample"] = [
            ACROSS_SEP.join([label, str(folder), sample] if sample in twice else [label, sample])
            for sample, folder in zip(table["sample"], table["folder"])
        ]
        table["org"] = label
        tables.append(table)
    if not tables:
        return pd.DataFrame(columns=[*cms.FRAME_COLUMNS, "org"])
    return pd.concat(tables, ignore_index=True)


def newest_sample(frames: pd.DataFrame) -> Optional[str]:
    """The sample measured last (highest scan id), or the last one listed."""
    if frames.empty:
        return None
    scans = pd.to_numeric(frames["scan"], errors="coerce")
    if scans.notna().any():
        return frames.loc[scans.idxmax(), "sample"]
    return frames["sample"].iloc[-1]


def in_order(own: pd.DataFrame) -> pd.DataFrame:
    """One sample's frames as they were measured: an in-situ run by its
    clock, a static sample by scan."""
    if own.empty:
        return own
    if (own["kind"] == "insitu").all():
        return own.iloc[np.argsort(cms.run_time(own)[0], kind="stable")]
    scans = pd.to_numeric(own["scan"], errors="coerce")
    return (
        own.assign(_scan=scans).sort_values(["_scan", "stem"], kind="stable").drop(columns="_scan")
    )


def curve_labels(own: pd.DataFrame) -> Dict[str, str]:
    """``{stem: label}`` of one sample's frames, *own* in order: what the
    name says (:func:`cms.frame_label`), an in-situ frame's time since the
    run started first. Labels are unique: a repeat gets ``(2)``, ``(3)`` …"""
    labels: Dict[str, str] = {}
    since = None
    if len(own) and (own["kind"] == "insitu").all():
        since, unit = cms.run_time(own)
    seen: Dict[str, int] = {}
    for i, row in enumerate(own.to_dict("records")):
        text = cms.frame_label(row) or str(row.get("stem") or "")
        if since is not None and np.isfinite(since[i]):
            text = (f"t {since[i]:.0f} s · " if unit.startswith("time") else "") + text
        seen[text] = seen.get(text, 0) + 1
        if seen[text] > 1:
            text = f"{text} ({seen[text]})"
        labels[str(row["stem"])] = text
    return labels


def normalised(q: np.ndarray, iq: np.ndarray, window) -> np.ndarray:
    """*iq* divided by its mean in the q *window* ``(lo, hi)``; as it is
    when the window holds none of it."""
    q, iq = np.asarray(q, float), np.asarray(iq, float)
    lo, hi = window
    inside = (q >= lo) & (q <= hi) & np.isfinite(iq)
    scale = np.nanmean(iq[inside]) if inside.any() else np.nan
    return iq / scale if np.isfinite(scale) and scale != 0 else iq


# ---------------------------------------------------------------------------
# Pickers
# ---------------------------------------------------------------------------


def _curves_key(key: str, scope: str, sample: str) -> str:
    return f"{key}_curves_{scope}_{sample}"


def _pick_evenly(target: str, stems: List[str], count_key: str) -> None:
    count = int(st.session_state.get(count_key) or 1)
    st.session_state[target] = [stems[i] for i in cms.evenly_spaced(len(stems), count)]


def pick_samples(frames: pd.DataFrame, key: str, *, scope: str = "") -> List[str]:
    """The samples to compare: the one measured last at first, then what
    you chose — kept per *scope* (the folder and detector shown)."""
    names = list(dict.fromkeys(frames["sample"]))
    target = f"{key}_samples_{scope}"
    coerce_choices(st.session_state, target, names)
    first = newest_sample(frames)
    return st.multiselect(
        f"Samples ({len(names)})",
        names,
        default=None if target in st.session_state else ([first] if first in names else None),
        key=target,
        placeholder="Choose the samples to compare (type to search)",
        help="Opens on the sample measured last. Each one chosen offers its curves below.",
    )


def pick_curves(own: pd.DataFrame, sample: str, key: str, *, scope: str = "") -> List[str]:
    """The curves (stems) chosen of one sample — its newest at first."""
    own = in_order(own)
    labels = curve_labels(own)
    stems = list(labels)
    target = _curves_key(key, scope, sample)
    coerce_choices(st.session_state, target, stems)
    kind = "in-situ run" if (own["kind"] == "insitu").all() else "static"
    with st.container(border=True):
        a, b, c = st.columns([5, 1, 1.2], vertical_alignment="bottom")
        chosen = a.multiselect(
            f"**{sample}** — {kind}, {len(stems)} curve{'s' if len(stems) != 1 else ''}",
            stems,
            default=None if target in st.session_state else stems[-1:],
            format_func=labels.get,
            key=target,
            placeholder="No curve of this sample",
        )
        count_key = f"{target}__n"
        b.number_input(
            "How many",
            min_value=1,
            max_value=max(len(stems), 1),
            value=min(5, max(len(stems), 1)),
            key=count_key,
            disabled=len(stems) < 2,
        )
        c.button(
            "Pick evenly spaced",
            key=action_key(st.session_state, f"{target}__even"),
            on_click=_pick_evenly,
            args=(target, stems, count_key),
            disabled=len(stems) < 2,
            help="Replace the choice with that many curves spread over the sample's "
            "frames, the first and the last included.",
        )
    return [s for s in chosen if s in labels]


# ---------------------------------------------------------------------------
# The whole comparison
# ---------------------------------------------------------------------------


def compare_samples(
    frames: pd.DataFrame,
    key: str,
    *,
    scope: str = "",
    title: str = "",
    logx: bool = True,
) -> Optional[dict]:
    """Choose samples, then curves of each, and draw them on one plot.

    Returns ``{"figure", "picked", "curves"}`` — the overlay, a table of the
    curves picked (sample, curve, scan, file) and the curves on one q axis
    (``q`` and a column per curve) — or None while nothing is picked.
    """
    # Imported here: the Org pieces need the Org pages' Streamlit caches.
    from pyscattviz.app.components.org import controls, figures
    from pyscattviz.app.components.org import state as org_state

    frames = frames[frames["cir"].map(lambda p: isinstance(p, str) and bool(p))]
    if frames.empty:
        st.info("No I(q) curves here.")
        return None
    chosen = pick_samples(frames, key, scope=scope)
    if not chosen:
        st.info("Choose one or more samples above; then pick the curves of each.")
        return None

    picked = []
    for sample in chosen:
        own = frames[frames["sample"] == sample]
        stems = pick_curves(own, sample, key, scope=scope)
        labels = curve_labels(in_order(own))
        rows = own.set_index(own["stem"].astype(str))
        for stem in stems:
            row = rows.loc[stem]
            row = row.iloc[0] if isinstance(row, pd.DataFrame) else row
            picked.append(
                dict(
                    sample=sample,
                    curve=labels[stem],
                    scan=row.get("scan"),
                    file=Path(str(row["cir"])).name,
                    path=str(row["cir"]),
                )
            )
    if not picked:
        st.info("No curve picked yet: choose some in the boxes above.")
        return None

    a, b, c = st.columns([1, 1, 2])
    log_q = a.checkbox("log q", value=logx, key=f"{key}_logx")
    log_i = b.checkbox("log I", value=True, key=f"{key}_logy")
    colour_by = c.radio(
        "Colour by",
        ["curve", "sample"],
        horizontal=True,
        key=f"{key}_colour_by",
        help="By sample: every curve of one sample in that sample's colour.",
    )
    shown = controls.curve_controls(f"{key}_lines")
    with st.expander("Normalise"):
        norm = st.toggle(
            "Divide each curve by its mean I in a q window", value=False, key=f"{key}_norm"
        )
        n1, n2 = st.columns(2)
        q_lo = n1.number_input("from q", value=1.0, format="%g", key=f"{key}_nlo")
        q_hi = n2.number_input("to q", value=1.2, format="%g", key=f"{key}_nhi")

    lines = []
    for item in picked:
        q, iq = org_state.load_iq(item["path"])
        if norm:
            iq = normalised(q, iq, (q_lo, q_hi))
        lines.append((f"{item['sample']} · {item['curve']}", q, iq))
    q0, stacked = cms.stack_iq([(q, iq) for _, q, iq in lines])
    limits = controls.ranges(
        key,
        {"Overlay": [("q", "q"), ("I", "I")]},
        fit={
            "q": figures.span(q0[np.isfinite(stacked).any(axis=0)], positive=log_q),
            "I": figures.span(stacked, positive=log_i),
        },
        fit_label="Fit to these curves",
    )
    line_colors = None
    if colour_by == "sample":
        palette = dict(zip(chosen, figures.colors(len(chosen), shown["cmap"] or "Viridis")))
        line_colors = [palette[item["sample"]] for item in picked]
    figure = figures.curves_figure(
        lines,
        logx=log_q,
        logy=log_i,
        offset=shown["offset"],
        cmap=shown["cmap"],
        line_colors=line_colors,
        x_range=limits["q"],
        y_range=limits["I"],
        width=shown["width"],
        markers=shown["markers"],
        legend=shown["legend"],
        title=title,
        ylabel="I(q) / ⟨I⟩" if norm else "I(q)",
        height=520,
    )
    st.plotly_chart(figure, key=f"{key}_overlay_chart")
    table = pd.DataFrame(picked).drop(columns="path")
    st.dataframe(table, hide_index=True, width="stretch")
    curves = pd.DataFrame(stacked.T, columns=[name for name, _, _ in lines])
    curves.insert(0, "q", q0)
    st.download_button(
        "These curves (CSV)",
        curves.to_csv(index=False),
        file_name=f"{key}_curves.csv",
        key=action_key(st.session_state, f"{key}_csv"),
    )
    return {"figure": figure, "picked": table, "curves": curves}


__all__ = [
    "ACROSS_SEP",
    "across",
    "frames_from_files",
    "newest_sample",
    "in_order",
    "curve_labels",
    "normalised",
    "pick_samples",
    "pick_curves",
    "compare_samples",
]
