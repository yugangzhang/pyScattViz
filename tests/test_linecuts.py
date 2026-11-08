"""Line cuts, as the explorers and Org Sample take them."""

from __future__ import annotations

import numpy as np
import pytest

from pyscattviz.app.components.linecuts import cut_bands, cuts_figure, cuts_table

Q = np.linspace(0.1, 2.0, 20)
PHI = np.linspace(-90.0, 90.0, 19)
STYLE = dict(color="Auto", marker="None", dash="Solid", width=2.0, size=6.0, opacity=1.0)


def _map():
    """``z[phi, q]``: q along x, φ along y, every value telling where it is."""
    return np.add.outer(PHI, 1000.0 * Q)


def test_a_band_in_y_gives_a_profile_along_x():
    curves, bands = cut_bands(_map(), Q, PHI, [0.0, 50.0], 10.0, band_on="y", name="φ")
    assert [name for name, _, _ in curves] == ["φ=0", "φ=50"]
    name, x, y = curves[0]
    assert np.array_equal(x, Q)
    assert y == pytest.approx(1000.0 * Q)  # rows -5, 0, 5 averaged
    assert bands[1]["y0"] == 45.0 and bands[1]["y1"] == 55.0
    assert (bands[1]["x0"], bands[1]["x1"]) == (Q.min(), Q.max())


def test_a_band_in_x_gives_a_profile_along_y():
    curves, bands = cut_bands(_map(), Q, PHI, [1.0], 0.2, band_on="x", name="q")
    name, x, y = curves[0]
    assert name == "q=1" and np.array_equal(x, PHI)
    inside = Q[(Q >= 0.9) & (Q <= 1.1)]
    assert y == pytest.approx(PHI + 1000.0 * inside.mean())
    assert (bands[0]["x0"], bands[0]["x1"]) == (0.9, 1.1)


def test_an_empty_band_is_drawn_but_gives_no_profile():
    curves, bands = cut_bands(_map(), Q, PHI, [5.0], 0.1, band_on="x", name="q")
    assert curves == [] and len(bands) == 1


def test_a_blanked_pixel_stays_out_of_the_cut():
    z = _map()
    z[9, 5] = np.nan  # φ = 0, a pixel the cleaning removed
    curves, _ = cut_bands(z, Q, PHI, [0.0], 1.0, band_on="y", name="φ")
    y = curves[0][2]
    assert np.isnan(y[5]) and np.isfinite(np.delete(y, 5)).all()


def test_the_band_axis_must_be_x_or_y():
    with pytest.raises(ValueError):
        cut_bands(_map(), Q, PHI, [0.0], 1.0, band_on="q")


def test_the_table_joins_cuts_on_their_x():
    curves = [
        ("a", np.array([1.0, 2.0]), np.array([10.0, 20.0])),
        ("b", np.array([2.0, 3.0]), np.array([5.0, 6.0])),
    ]
    table = cuts_table(curves, "q")
    assert list(table.columns) == ["q", "I[a]", "I[b]"]
    assert table["q"].tolist() == [1.0, 2.0, 3.0]
    assert table["I[b]"].isna().tolist() == [True, False, False]
    assert list(cuts_table([], "q").columns) == ["q"]


def test_the_figure_has_a_trace_per_cut_and_log_ranges_in_log_units():
    curves, _ = cut_bands(_map(), Q, PHI, [0.0, 50.0], 10.0, band_on="y", name="φ")
    figure = cuts_figure(curves, "q (Å⁻¹)", style=STYLE, x_range=(0.1, 1.0), logx=True)
    assert [t.name for t in figure.data] == ["φ=0", "φ=50"]
    assert figure.layout.xaxis.type == "log"
    assert list(figure.layout.xaxis.range) == pytest.approx([-1.0, 0.0])
