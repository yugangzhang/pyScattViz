"""One sample of the open org: every product of one frame, and every angle
of a spot — or the frame's place in its in-situ run."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

from pyscattviz.app.auth import require_password
from pyscattviz.app.state import action_key, coerce_choice, keep_widget_state

# Wide, as every page: opened directly (a reload) a page gets no layout from Home.
st.set_page_config(page_title="Org Sample", page_icon="🖼️", layout="wide")
keep_widget_state(st.session_state)
require_password()

from pyscattviz.app.components import linecuts  # noqa: E402
from pyscattviz.app.components import scattering as sv  # noqa: E402
from pyscattviz.app.components.cleaning import render_cleaning_controls  # noqa: E402
from pyscattviz.app.components.maskeditor import (  # noqa: E402
    add_selection_grid,
    render_selection_capture,
)
from pyscattviz.app.components.org import controls, figures, state  # noqa: E402
from pyscattviz.dataio import DataReadError  # noqa: E402
from pyscattviz.org import cms  # noqa: E402

state.on_page()
state.require_source()

st.title("🖼️ One sample")
frames = state.frames()
if frames.empty:
    st.info("Nothing is reduced yet.")
    st.stop()

a, b, c = st.columns([1, 2, 1])
folder = controls.pick_folder(frames, "svorg_one", container=a)
sample = controls.pick_sample(frames, folder, "svorg_one", container=b)
if sample is None:
    st.stop()
part = cms.frames_of(frames, folder, sample)
det = controls.pick_detector(part, "svorg_one", container=c)
part = part[part["det_folder"] == det]
kind = part["kind"].iloc[0]

# ---------------------------------------------------------------------------
# Which frame
# ---------------------------------------------------------------------------

if kind == "static":
    spots = part.drop_duplicates(list(cms.SPOT))[list(cms.SPOT)]
    spot_labels = [
        cms.frame_label(spot) or f"spot {i + 1}" for i, spot in enumerate(spots.to_dict("records"))
    ]
    a, b, c = st.columns([1, 2, 1])
    coerce_choice(st.session_state, "svorg_one_spot", range(len(spots)))
    spot = (
        a.selectbox(
            "Spot", range(len(spots)), format_func=lambda i: spot_labels[i], key="svorg_one_spot"
        )
        if len(spots) > 1
        else 0
    )
    where = spots.iloc[min(spot, len(spots) - 1)].to_dict()
    at_spot = cms.at_spot(part, where)
    th = controls.pick_angle(at_spot, "svorg_one", container=b)
    at_angle = at_spot if th is None else at_spot[np.isclose(at_spot["th"], th)]
    repeats = at_angle["scan"].tolist()
    coerce_choice(st.session_state, "svorg_one_repeat", range(len(repeats)))
    pick = (
        c.selectbox(
            "Repeat",
            range(len(repeats)),
            format_func=lambda i: (
                f"scan {int(repeats[i])}" if pd.notna(repeats[i]) else f"#{i + 1}"
            ),
            key="svorg_one_repeat",
        )
        if len(repeats) > 1
        else 0
    )
    row = at_angle.iloc[min(pick, len(at_angle) - 1)]
else:
    a, b = st.columns([1, 3])
    th = controls.pick_angle(part, "svorg_one", container=a)
    run = part if th is None else part[np.isclose(part["th"], th)]
    t, t_label = cms.run_time(run)
    order = np.argsort(t, kind="stable")
    run, t = run.iloc[order], t[order]
    i = controls.pick_frame(
        len(run),
        "svorg_one_frame",
        f"{folder}|{sample}|{det}|{th}",
        label=f"Frame in the run ({len(run)} frames)",
        container=b,
    )
    row = run.iloc[i]
    b.caption(f"{t_label} {t[i]:g} · {cms.frame_label(row.to_dict())}")

st.caption(f"`{row['stem']}`")

# ---------------------------------------------------------------------------
# How it is shown
# ---------------------------------------------------------------------------

qimage = None
if isinstance(row["qimg"], str):
    try:
        qimage = state.load_qimage_data(row["qimg"])
    except DataReadError as exc:  # caught half-written by the reduction
        st.warning(str(exc))
has_qphi = isinstance(row["qphi"], str)
has_qr = sv.qimage_has_qr(qimage)
show = controls.display_options("svorg_one", qr=has_qr, logx=str(det).lower().startswith("saxs"))
mode = show["qmode"] if has_qr else "qx"


def _preview():
    """The map the hot-pixel thresholds are judged on: this frame's."""
    try:
        if qimage is not None:
            return sv.resolve_qimage(qimage, "qx")[0]
        if has_qphi:
            return state.load_qphi(row["qphi"])[2]
    except (DataReadError, KeyError, TypeError, ValueError):
        return None
    return None


# Hot pixels, the vote for the recurring ones, the exclusion mask: the
# explorers' controls, applied to this frame's maps, its line cuts and the
# I(q) re-integrated from its q–φ map.
with st.container(border=True):
    st.markdown("**🧹 Hot pixels and exclusion mask**")
    vote = frames[(frames["folder"] == folder) & (frames["det_folder"] == det)]
    cleaning = render_cleaning_controls(
        "svorg_one",
        vote.assign(
            has_qphi=vote["qphi"].map(lambda p: isinstance(p, str)),
            has_qimg=vote["qimg"].map(lambda p: isinstance(p, str)),
        ),
        preview_image=_preview(),
    )
    st.caption(
        f"The recurring pixels are voted on over the frames of {folder} on {det}. "
        "The curves below the frame are the reduction's, as it wrote them."
    )

# The line cuts: a band at each centre on the q-image or the q–φ map,
# averaged into a profile (as on the explorers).
cut_sources = {}
if qimage is not None:
    cut_sources[f"q-image ({mode}–qz)"] = "qimage"
if has_qphi:
    cut_sources["q–φ map"] = "qphi"
cuts = None
with st.expander("✂️ Line-cuts"):
    if not cut_sources:
        st.caption("This frame has no q-image or q–φ map to cut.")
    else:
        a, b, c, d = st.columns([1.3, 1.6, 1.3, 1])
        coerce_choice(st.session_state, "svorg_one_cut_source", list(cut_sources))
        source = cut_sources[a.selectbox("Cut on", list(cut_sources), key="svorg_one_cut_source")]
        # {direction: (the band's axis, its name, the profile's x label)}
        if source == "qimage":
            directions = {
                f"{mode}-cut  (I vs {mode}, fixed qz band)": ("y", "qz", f"{mode} (Å⁻¹)"),
                f"qz-cut  (I vs qz, fixed {mode} band)": ("x", mode, "qz (Å⁻¹)"),
            }
        else:
            directions = {
                "q-cut  (I vs φ, fixed q band)": ("x", "q", "φ (°)"),
                "φ-cut  (I vs q, fixed φ band)": ("y", "φ", "q (Å⁻¹)"),
            }
        key = f"svorg_one_cut_dir_{source}"
        coerce_choice(st.session_state, key, list(directions))
        band_on, band, along = directions[b.selectbox("Direction", list(directions), key=key)]
        centers = sv.parse_centers(
            c.text_input(
                f"{band} centre(s)",
                key=f"svorg_one_cut_centers_{band}",
                placeholder="e.g. 1.4, 1.8" if band != "φ" else "e.g. 0, 90",
                help="Comma or space separated; one profile per centre.",
            )
        )
        width = d.number_input(
            f"{band} width",
            value=10.0 if band == "φ" else 0.05,
            min_value=0.0,
            step=1.0 if band == "φ" else 0.01,
            format="%.3f",
            key=f"svorg_one_cut_width_{band}",
        )
        if centers:
            cuts = dict(
                source=source, band_on=band_on, band=band, along=along, centers=centers, width=width
            )

measured = sv.frame_axis_ranges(row, mode)
covers = [
    f"{name} {pair[0]:+.3g} … {pair[1]:+.3g}"
    for name, pair in (
        (mode, measured.get(mode)),
        ("qz", measured.get("qz")),
        ("q–φ q", measured.get("qphi_q")),
        ("φ", measured.get("phi")),
        ("I(q) q", measured.get("cir_q")),
    )
    if pair
]
below = "Every angle" if kind == "static" else "Its run"
limits = controls.ranges(
    "svorg_one",
    {
        "q-image": [("qimg_I", "I"), ("qimg_x", mode), ("qimg_z", "qz")],
        "q–φ": [("qphi_I", "I"), ("qphi_q", "q"), ("qphi_phi", "φ")],
        "I(q)": [("iq_q", "q"), ("iq_I", "I")],
        "Line-cuts": [("cut_x", cuts["along"] if cuts else "along the cut"), ("cut_I", "I")],
        f"{below} (below; q as I(q))": [("below_I", "I")],
    },
    fit={
        "qimg_x": measured.get(mode),
        "qimg_z": measured.get("qz"),
        "qphi_q": measured.get("qphi_q"),
        "qphi_phi": measured.get("phi"),
        "iq_q": measured.get("cir_q"),
        "iq_I": measured.get("cir_I"),
    },
    note="This frame covers " + " · ".join(covers) if covers else "",
)
with st.expander("I(q) curve style"):
    style = controls.curve_style("svorg_one_iq_style", width=1.6)

# ---------------------------------------------------------------------------
# The frame
# ---------------------------------------------------------------------------

drawn, tables, arrays = {}, {}, {}  # what is drawn, to be saved at the end
cut_curves = []


def _map(title: str, figure, z, x, y, space: str, chart: str) -> list:
    """Draw the map *z*: the line-cut bands over it, and box or lasso select
    on it while regions are drawn for the mask. Returns the cuts taken on it."""
    curves = []
    if cuts and cuts["source"] == space:
        curves, bands = linecuts.cut_bands(
            z, x, y, cuts["centers"], cuts["width"], band_on=cuts["band_on"], name=cuts["band"]
        )
        for band in bands:
            figure.add_shape(**band)
    if cleaning.drawing:
        figure.update_layout(dragmode="select")
        add_selection_grid(figure, x, y)
        event = st.plotly_chart(
            figure,
            key=chart,
            on_select="rerun",
            selection_mode=("box", "lasso"),
        )
        render_selection_capture("svorg_one", event, space)
    else:
        st.plotly_chart(figure, key=chart)
    drawn[title] = figure
    return curves


left, right = st.columns(2)
with left:
    z, qx, qz, xlabel, _ = cleaning.clean_qimage(row, mode) if qimage is not None else (None,) * 5
    if z is not None:
        arrays["q-image"] = {"qimg": z, mode: np.asarray(qx), "qz": np.asarray(qz)}
        cut_curves += _map(
            "q-image",
            figures.image_figure(
                z,
                qx,
                qz,
                xlabel,
                "qz (Å⁻¹)",
                title="q-image",
                cmap=show["cmap"],
                log=show["log"],
                vmin=limits["qimg_I"][0],
                vmax=limits["qimg_I"][1],
                x_range=limits["qimg_x"],
                y_range=limits["qimg_z"],
                aspect=show["aspect"],
                height=show["height"],
            ),
            z,
            qx,
            qz,
            "qimage",
            "svorg_one_qimg_chart",
        )
    else:
        st.caption("no q-image for this frame")
with right:
    q, phi, qphi, _ = cleaning.clean_qphi(row) if has_qphi else (None,) * 4
    if qphi is not None:
        arrays["q–φ"] = {"qphi": qphi, "q": np.asarray(q), "phi": np.asarray(phi)}
        cut_curves += _map(
            "q–φ",
            figures.image_figure(
                qphi,
                q,
                phi,
                "q (Å⁻¹)",
                "φ (°)",
                title="q–φ",
                cmap=show["cmap"],
                log=show["log"],
                vmin=limits["qphi_I"][0],
                vmax=limits["qphi_I"][1],
                x_range=limits["qphi_q"],
                y_range=limits["qphi_phi"],
                xlog=show["logx"],
                height=show["height"],
            ),
            qphi,
            q,
            phi,
            "qphi",
            "svorg_one_qphi_chart",
        )
    else:
        st.caption("no q–φ map for this frame")

left, right = st.columns(2)
with left:
    if isinstance(row["cir"], str):
        q, iq = state.load_iq(row["cir"])
        lines = [("I(q) · reduction", q, iq)]
        # The reduction's I(q) was written before anyone looked at the frame:
        # the hot pixels are in it, and so is every region masked since. The
        # curve that answers to them is re-integrated from the cleaned q–φ map.
        clean_q, clean_i, _ = cleaning.curve(row) if has_qphi and cleaning.active else (None,) * 3
        if clean_q is not None:
            lines.append(
                ("I(q) · re-integrated − " + ", ".join(cleaning.describe()), clean_q, clean_i)
            )
        drawn["I(q)"] = figures.curves_figure(
            lines,
            logx=show["logx"],
            logy=show["logy"],
            x_range=limits["iq_q"],
            y_range=limits["iq_I"],
            title="circular average",
            legend=len(lines) > 1,
            line_colors=["#1f2a44", "#1f77b4"],
            style=style,
            height=show["height"],
        )
        st.plotly_chart(drawn["I(q)"], key="svorg_one_iq_chart")
        tables["I(q)"] = linecuts.cuts_table(lines, "q")
        st.download_button(
            "I(q) (CSV)",
            Path(row["cir"]).read_bytes(),
            file_name=Path(row["cir"]).name,
            key=action_key(st.session_state, "svorg_one_iq_csv"),
        )
    else:
        st.caption("no I(q) for this frame")
with right:
    if isinstance(row["qc"], str) and Path(row["qc"]).is_file():
        st.image(row["qc"], caption="the reduction's QC panel", width="stretch")
    else:
        st.caption("no QC panel for this frame (in-situ runs keep one in every few frames)")

if cuts:
    st.subheader("Line-cuts")
    if not cut_curves:
        st.warning("No data in the chosen band(s): check the centres and the width.")
    else:
        with st.expander("Line-cut curve style"):
            cut_style = controls.curve_style("svorg_one_cut_style", width=2.0)
        # A band in y gives a profile along x: q on the q–φ map, q∥ on the q-image.
        drawn["Line-cuts"] = linecuts.cuts_figure(
            cut_curves,
            cuts["along"],
            style=cut_style,
            x_range=limits["cut_x"],
            y_range=limits["cut_I"],
            logx=show["logx"] and cuts["band_on"] == "y",
            logy=show["logy"],
            height=show["height"],
        )
        st.plotly_chart(drawn["Line-cuts"], key="svorg_one_cut_chart")
        tables["Line-cuts"] = linecuts.cuts_table(cut_curves, cuts["along"])
        st.download_button(
            "The line-cuts (CSV)",
            tables["Line-cuts"].to_csv(index=False),
            file_name=f"linecuts_{row['stem']}.csv",
            key=action_key(st.session_state, "svorg_one_cut_csv"),
        )

# ---------------------------------------------------------------------------
# Around it
# ---------------------------------------------------------------------------

if kind == "static":
    st.subheader("Every angle at this spot")
    latest = (
        at_spot.dropna(subset=["cir", "th"])
        .sort_values("scan")
        .groupby("th")
        .tail(1)
        .sort_values("th")
    )
    if len(latest) > 1:
        lines_shown = controls.curve_controls("svorg_one_angles")
        q, stack = state.stack(tuple(latest["cir"]))
        lines = [(f"θ {r.th:g}°", q, stack[k]) for k, r in enumerate(latest.itertuples())]
        drawn[below] = figures.curves_figure(
            lines,
            logx=show["logx"],
            logy=show["logy"],
            offset=lines_shown["offset"],
            cmap=lines_shown["cmap"],
            x_range=limits["iq_q"],
            y_range=limits["below_I"],
            width=lines_shown["width"],
            markers=lines_shown["markers"],
            legend=lines_shown["legend"],
            height=show["height"],
            title=f"{sample} · {cms.frame_label(where)}",
        )
        st.plotly_chart(drawn[below], key="svorg_one_angles_chart")
        tables[below] = linecuts.cuts_table(lines, "q")
        st.caption(
            "The newest frame at each angle. Below the critical angle the "
            "beam sees the surface only; above it, the whole film."
        )
    else:
        st.caption("One angle at this spot.")
else:
    st.subheader("This frame in its run")
    chosen = [("first", run.iloc[0]), ("this", row), ("last", run.iloc[-1])]
    chosen = [(n, r) for n, r in chosen if isinstance(r["cir"], str)]
    if chosen:
        lines_shown = controls.curve_controls("svorg_one_run", colormap=False)
        q, stack = state.stack(tuple(r["cir"] for _, r in chosen))
        lines = [
            (f"{n} · {cms.frame_label(r.to_dict())}", q, stack[k])
            for k, (n, r) in enumerate(chosen)
        ]
        drawn[below] = figures.curves_figure(
            lines,
            logx=show["logx"],
            logy=show["logy"],
            offset=lines_shown["offset"],
            x_range=limits["iq_q"],
            y_range=limits["below_I"],
            line_colors=["#9aa5b1", "#d62728", "#1f2a44"][: len(lines)],
            width=lines_shown["width"],
            markers=lines_shown["markers"],
            legend=lines_shown["legend"],
            height=show["height"],
        )
        st.plotly_chart(drawn[below], key="svorg_one_run_chart")
        tables[below] = linecuts.cuts_table(lines, "q")
    state.page_link("pages/18_Org_In_situ.py", "The whole run on In-situ", "⏱️")

org = state.org()
if org is not None and sample in org.project.samples:
    kept = org.project.samples[sample]
    if kept.notes or kept.tags:
        st.subheader("Kept in the org")
        if kept.tags:
            st.caption("tags: " + ", ".join(sorted(kept.tags)))
        if kept.notes:
            st.markdown(kept.notes if isinstance(kept.notes, str) else str(kept.notes))

controls.save_panels(
    "Org Sample",
    "svorg_one",
    drawn,
    row["stem"],
    experiment=state.title(),
    tables=tables,
    arrays=arrays,
)
