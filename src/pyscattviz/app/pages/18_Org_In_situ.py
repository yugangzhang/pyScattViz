"""In-situ runs of the open org: a run as a waterfall against time, RH or
T; the cell's readings; any frame of it; a peak followed along it."""

from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from pyscattviz.app.auth import require_password
from pyscattviz.app.state import action_key, coerce_choice, keep_widget_state

# Wide, as every page: opened directly (a reload) a page gets no layout from Home.
st.set_page_config(page_title="Org In situ", page_icon="⏱️", layout="wide")
keep_widget_state(st.session_state)
require_password()

from pyscattviz.app.components import scattering as sv  # noqa: E402
from pyscattviz.app.components.org import controls, figures, state  # noqa: E402
from pyscattviz.dataio import DataReadError  # noqa: E402
from pyscattviz.org import analysis, cms  # noqa: E402

state.on_page()
state.require_source()

st.title("⏱️ In-situ")
frames = state.frames()
runs = frames[(frames["kind"] == "insitu") & frames["cir"].map(lambda p: isinstance(p, str))]
if runs.empty:
    st.info(
        "No in-situ run has an I(q) yet. A run's frames carry an elapsed "
        "time in their names (`<series>_<idx>_<t>s_x…` or `<series>_<t>s_x…`)."
    )
    st.stop()

a, b, c = st.columns([1, 2, 1])
folder = controls.pick_folder(runs, "svorg_run", container=a, filter=True)
if folder is None:
    st.stop()
series = controls.pick_sample(runs, folder, "svorg_run", label="Run", container=b)
if series is None:
    st.stop()
part = cms.frames_of(runs, folder, series)
det = controls.pick_detector(part, "svorg_run", container=c)
part = part[part["det_folder"] == det]

a, b = st.columns([2, 1])
th = controls.pick_angle(
    part,
    "svorg_run",
    container=a,
    label="Incident angle (°) — a run alternating angles is a run per angle",
)
th_text = "" if th is None else f"θ {th:g}°"
th_file = "" if th is None else f"_th{th:g}"
axes = [
    k
    for k in cms.RUN_AXES
    if k == "time" or np.isfinite(pd.to_numeric(part[k], errors="coerce")).any()
]
coerce_choice(st.session_state, "svorg_run_axis", axes)
axis = b.selectbox("Against", axes, format_func=lambda k: cms.RUN_AXES[k], key="svorg_run_axis")
first_qimg = next((p for p in part["qimg"] if isinstance(p, str)), None)
try:
    has_qr = first_qimg is not None and sv.qimage_has_qr(state.load_qimage_data(first_qimg))
except DataReadError:
    has_qr = False
show = controls.display_options("svorg_run", qr=has_qr, logx=str(det).lower().startswith("saxs"))
limits = controls.ranges(
    "svorg_run",
    {
        "Waterfall": [("map_I", "I"), ("q", "q (every I(q))"), ("axis", cms.RUN_AXES[axis])],
        "First · this · last": [("iq_I", "I")],
        "Frames along the run": [("along_I", "I")],
        "q-image": [
            ("qimg_I", "I"),
            ("qimg_x", "qr" if has_qr and show["qmode"] == "qr" else "qx"),
            ("qimg_z", "qz"),
        ],
    },
)
lines_shown = controls.curve_controls("svorg_run_lines")
every = controls.live("svorg_run")


@st.fragment(run_every=f"{every}s" if every else None)
def body() -> None:
    if every:
        state.rescan()
        state.sync_org()
    drawn, tables, arrays = {}, {}, {}
    draw(drawn, tables, arrays)
    controls.save_panels(
        "Org In-situ",
        "svorg_run",
        drawn,
        f"{series}{th_file}",
        experiment=state.title(),
        tables=tables,
        arrays=arrays,
    )


def draw(drawn: dict, tables: dict, arrays: dict) -> None:
    """The run's panels; each is kept in *drawn*, with its table or arrays,
    as it is drawn."""
    now = state.frames()
    run = cms.frames_of(now, folder, series, det_folder=det, th=th)
    run = run[run["cir"].map(lambda p: isinstance(p, str))]
    if run.empty:
        st.info("No reduced frames in this run yet.")
        return
    t, t_label = cms.run_time(run)
    order = np.argsort(t, kind="stable")
    run, t = run.iloc[order], t[order]
    values, v_label = (t, t_label) if axis == "time" else cms.run_axis(run, axis)

    with st.spinner(f"Reading {len(run)} I(q) …"):
        q, stack = state.stack(tuple(run["cir"]))
    st.caption(
        f"{len(run)} reduced frames · {t_label} {t[0]:g}–{t[-1]:g} · "
        f"exposure {cms.span(run['exposure_s'])} s"
    )

    i = controls.pick_frame(len(run), "svorg_run_frame", f"{folder}|{series}|{det}|{th}")
    row = run.iloc[i]
    st.caption(f"{t_label} {t[i]:g} · {cms.frame_label(row.to_dict())} · `{row['stem']}`")

    left, right = st.columns([3, 2])
    with left:
        keep = controls.q_window(q, limits["q"])
        drawn["Waterfall"] = figures.waterfall_figure(
            q[keep],
            values,
            stack[:, keep],
            v_label,
            title=" · ".join(x for x in (series, th_text) if x),
            cmap=show["cmap"],
            log=show["log"],
            logq=show["logx"],
            vmin=limits["map_I"][0],
            vmax=limits["map_I"][1],
            y_range=limits["axis"],
            marker=values[i],
            height=show["height"] + 40,
        )
        st.plotly_chart(drawn["Waterfall"], key="svorg_run_waterfall_chart")
    with right:
        lines = [
            (f"first ({t[0]:g})", q, stack[0]),
            (f"this ({t[i]:g})", q, stack[i]),
            (f"last ({t[-1]:g})", q, stack[-1]),
        ]
        drawn["First · this · last"] = figures.curves_figure(
            lines,
            logx=show["logx"],
            logy=show["logy"],
            x_range=limits["q"],
            y_range=limits["iq_I"],
            line_colors=["#9aa5b1", "#d62728", "#1f2a44"],
            width=lines_shown["width"],
            markers=lines_shown["markers"],
            legend=lines_shown["legend"],
            title="I(q)",
            height=show["height"] + 40,
        )
        st.plotly_chart(drawn["First · this · last"], key="svorg_run_frame_iq_chart")
        tables["First · this · last"] = pd.DataFrame(
            {"q": q, **{name: iq for name, _, iq in lines}}
        )

    readings = {
        "RH (%)": pd.to_numeric(run["RH"], errors="coerce").to_numpy(float),
        "T (°C)": pd.to_numeric(run["T_C"], errors="coerce").to_numpy(float),
    }
    if any(np.isfinite(v).any() for v in readings.values()):
        drawn["Cell readings"] = figures.conditions_figure(t, readings, t_label, marker=t[i])
        st.plotly_chart(drawn["Cell readings"], key="svorg_run_conditions_chart")
        tables["Cell readings"] = pd.DataFrame(
            {t_label: t, **readings, "stem": run["stem"].to_numpy()}
        )

    if isinstance(row["qimg"], str) and st.toggle(
        "Show the q-image of this frame", value=False, key="svorg_run_show_qimg"
    ):
        try:
            z, qx, qz, mask, xlabel = state.load_qimage(row["qimg"], show["qmode"])
        except DataReadError as exc:  # caught half-written by the reduction
            st.warning(str(exc))
        else:
            drawn["q-image"] = figures.image_figure(
                z,
                qx,
                qz,
                xlabel,
                "qz (Å⁻¹)",
                mask=mask,
                title="q-image",
                cmap=show["cmap"],
                log=show["log"],
                vmin=limits["qimg_I"][0],
                vmax=limits["qimg_I"][1],
                x_range=limits["qimg_x"],
                y_range=limits["qimg_z"],
                aspect=show["aspect"],
                height=show["height"] + 100,
            )
            st.plotly_chart(drawn["q-image"], key="svorg_run_qimg_chart")
            arrays["q-image"] = {"qimg": z, xlabel.split(" ")[0]: qx, "qz": qz}

    table = pd.DataFrame(stack.T, columns=[f"{v:g}" for v in values])
    table.insert(0, "q", q)
    tables["Waterfall"] = table
    st.download_button(
        f"The waterfall (CSV: q, then a column per {v_label})",
        table.to_csv(index=False),
        file_name=f"{series}{th_file}_waterfall.csv",
        key=action_key(st.session_state, "svorg_run_csv"),
    )

    if len(run) < 2:
        return
    st.subheader("Frames along the run")
    a, _ = st.columns([1, 3])
    kept = st.session_state.get("svorg_run_count")
    if isinstance(kept, (int, float)) and not 2 <= kept <= len(run):
        # A count kept from a longer run is brought inside this one.
        st.session_state["svorg_run_count"] = int(min(max(kept, 2), len(run)))
    count = a.number_input("How many", 2, len(run), min(12, len(run)), key="svorg_run_count")
    pick = cms.evenly_spaced(len(run), int(count))
    finite = values[np.isfinite(values)]
    lo, hi = (float(finite.min()), float(finite.max())) if finite.size else (0.0, 1.0)
    cmap = lines_shown["cmap"] or "Viridis"
    drawn["Frames along the run"] = figures.curves_figure(
        [(f"{values[k]:g}", q, stack[k]) for k in pick],
        logx=show["logx"],
        logy=show["logy"],
        offset=lines_shown["offset"],
        cmap=cmap,
        line_colors=figures.value_colors(values[pick], cmap, lo, hi),
        x_range=limits["q"],
        y_range=limits["along_I"],
        width=lines_shown["width"],
        markers=lines_shown["markers"],
        legend=False,
        colorbar=(v_label, lo, hi),
        title=f"coloured by {v_label}",
        height=show["height"] + 60,
    )
    st.plotly_chart(drawn["Frames along the run"], key="svorg_run_along_chart")
    tables["Frames along the run"] = table.iloc[:, [0, *(1 + pick)]]

    st.subheader("A peak along the run")
    st.caption(
        "In a q window, above a straight line between its ends: the peak's area, "
        "position and width in every frame — quick numbers to follow a "
        "transition by, not a fit."
    )
    qs = q[np.isfinite(q)]
    if not qs.size:
        return
    a, b = st.columns(2)
    p_lo = a.number_input(
        "from q", value=float(np.round(np.quantile(qs, 0.4), 3)), format="%g", key="svorg_run_plo"
    )
    p_hi = b.number_input(
        "to q", value=float(np.round(np.quantile(qs, 0.6), 3)), format="%g", key="svorg_run_phi"
    )
    found = analysis.peaks(q, stack, p_lo, p_hi)
    drawn["Peak along the run"] = figures.trend_figure(
        values,
        {"area": found["area"], "q of max (Å⁻¹)": found["q_max"], "FWHM (Å⁻¹)": found["fwhm"]},
        v_label,
        marker=values[i],
        height=520,
    )
    st.plotly_chart(drawn["Peak along the run"], key="svorg_run_peak_chart")
    found.insert(0, v_label, values)
    found.insert(1, "stem", run["stem"].to_numpy())
    tables["Peak along the run"] = found
    st.download_button(
        "The peak along the run (CSV)",
        found.to_csv(index=False),
        file_name=f"{series}{th_file}_peak_{p_lo:g}-{p_hi:g}.csv",
        key=action_key(st.session_state, "svorg_run_peak_csv"),
    )


body()
st.caption(
    "Several runs side by side: **Compare samples**, with the run's last (or first, or mean) frame."
)
state.page_link("pages/17_Org_Compare.py", "Compare samples", "📈")
