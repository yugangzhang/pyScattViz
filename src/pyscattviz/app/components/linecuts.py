"""Line cuts of a 2D map: a band at each centre, averaged into a profile.

The GISAXS/GIWAXS and transmission explorers and *Org Sample* cut the same
way, so the cut, the bands drawn over the map, the table and the figure of the
profiles are made here once::

    curves, bands = cut_bands(qphi, q, phi, [1.4, 1.8], 0.05, band_on="x", name="q")
    figure = cuts_figure(curves, "φ (deg)", style=style)
    table = cuts_table(curves, "φ (deg)")

A map is ``z[y, x]``, as every panel draws it: a q–φ map is ``qphi[phi, q]``,
a q-image ``qimg[qz, qx]``. The map should be cleaned already (hot pixels,
exclusion mask: :mod:`.cleaning`) — a cut averages whatever it is given, and
a pixel blanked on the panel but not in the cut puts the defect back.
"""

from __future__ import annotations

from typing import List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from pyscattviz.app.components.scattering import (
    apply_curve_style,
    axrange,
    band_profile,
    style_1d_axes,
)

__all__ = ["BAND_FILL", "BAND_LINE", "cut_bands", "cuts_table", "cuts_figure"]

BAND_FILL = "rgba(255,0,0,0.15)"
BAND_LINE = "crimson"

Curve = Tuple[str, np.ndarray, np.ndarray]


def cut_bands(
    z,
    x,
    y,
    centers: Sequence[float],
    width: float,
    *,
    band_on: str = "y",
    name: str = "",
    mask=None,
) -> Tuple[List[Curve], List[dict]]:
    """Profiles of the map ``z[y, x]`` in a band ``centre ± width/2`` at each
    centre, and the bands as Plotly rectangles to lay over the map.

    *band_on* ``"y"`` takes the band in y and the profile along x (a qz band
    of a q-image, I against q∥; a φ band of a q–φ map, I against q); ``"x"``
    the band in x and the profile along y. Each profile is named
    ``<name>=<centre>``. A band with no data in it gives no profile, but its
    rectangle is still drawn, so the user can see where it fell.
    """
    if band_on not in ("x", "y"):
        raise ValueError(f"band_on must be 'x' or 'y', not {band_on!r}")
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    curves: List[Curve] = []
    shapes: List[dict] = []
    for center in centers:
        lo, hi = center - width / 2, center + width / 2
        if band_on == "y":
            found = band_profile(z, x, y, center, width, mask)
            where = dict(x0=float(x.min()), x1=float(x.max()), y0=lo, y1=hi)
        else:
            found = band_profile(z, y, x, center, width, mask)
            where = dict(x0=lo, x1=hi, y0=float(y.min()), y1=float(y.max()))
        if found:
            curves.append((f"{name}={center:g}", found[0], found[1]))
        shapes.append(
            dict(
                type="rect",
                xref="x",
                yref="y",
                fillcolor=BAND_FILL,
                line=dict(color=BAND_LINE, width=1),
                **where,
            )
        )
    return curves, shapes


def cuts_table(curves: Sequence[Curve], xlabel: str) -> pd.DataFrame:
    """Every profile in one table: *xlabel*, then ``I[<name>]`` per cut,
    outer-joined on x (blank where a cut has no point)."""
    tables = [pd.DataFrame({xlabel: xa, f"I[{name}]": ya}) for name, xa, ya in curves]
    if not tables:
        return pd.DataFrame(columns=[xlabel])
    out = tables[0]
    for table in tables[1:]:
        out = out.merge(table, on=xlabel, how="outer")
    return out.sort_values(xlabel)


def cuts_figure(
    curves: Sequence[Curve],
    xlabel: str,
    *,
    style: dict,
    x_range: Optional[Tuple] = None,
    y_range: Optional[Tuple] = None,
    logx: bool = False,
    logy: bool = True,
    height: int = 420,
) -> go.Figure:
    """The profiles overlaid, coloured along Turbo unless *style* names a
    colour (:func:`~.scattering.curve_style_controls`); *x_range* and
    *y_range* are ``(lo, hi)``, either None for auto."""
    x_range = x_range or (None, None)
    y_range = y_range or (None, None)
    colors = px.colors.sample_colorscale("Turbo", np.linspace(0, 1, max(1, len(curves))))
    figure = go.Figure()
    for (name, xa, ya), color in zip(curves, colors):
        trace = apply_curve_style(dict(x=xa, y=ya, name=name), style, base_color=color)
        figure.add_trace(go.Scatter(**trace))
    figure.update_xaxes(title_text=xlabel, range=axrange(x_range[0], x_range[1], logx))
    figure.update_yaxes(title_text="I (band mean)", range=axrange(y_range[0], y_range[1], logy))
    style_1d_axes(figure, logx, logy)
    figure.update_layout(
        height=height,
        template="plotly_white",
        margin=dict(l=60, r=15, t=25, b=50),
        legend=dict(orientation="h", y=1.05),
    )
    return figure
