"""Synthetic XEUSS-style files exercise discovery, readers and the actual pages."""

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from conftest import choose_file, choose_files, open_tab
from streamlit.testing.v1 import AppTest

from pyscattviz.app.components.files import collect_files
from pyscattviz.dataio import (
    DataReadError,
    curve_columns,
    guess_kind,
    read_curve,
    read_image,
    read_image_bytes,
    read_table,
)
from pyscattviz.discovery import classify_folder, find_files
from pyscattviz.studio import read_array_bundle, read_numeric_table

PAGES = Path(__file__).parents[1] / "src" / "pyscattviz" / "app" / "pages"
PIXELS = np.arange(30, dtype=float).reshape(5, 6) - 2.0
CURVE = np.array([[0.01, 20.0, 2.0], [0.02, 0.0, 0.5], [0.03, 5.0, 1.0]])


def edf_bytes(pixels=PIXELS, byte_order="LowByteFirst"):
    """Build an EDF independently of the library used to decode it."""

    dtype = "<f4" if byte_order == "LowByteFirst" else ">f4"
    binary = np.asarray(pixels, dtype=dtype).tobytes()
    header = (
        "{\nEDF_DataBlockID = 0.Image.Psd ;\nEDF_HeaderSize = 1024 ;\n"
        f"EDF_BinarySize = {len(binary)} ;\nSize = {len(binary)} ;\n"
        f"ByteOrder = {byte_order} ;\nDataType = FloatValue ;\n"
        f"Dim_1 = {pixels.shape[1]} ;\nDim_2 = {pixels.shape[0]} ;\n"
        "HeaderID = EH:000000:000000:000000 ;\nImage = 0 ;\n"
        "Dummy = -1.5 ;\nDDummy = 0.6 ;\nPSize_1 = 0.000172 ;\n"
        "PSize_2 = 0.000172 ;\nSampleDistance = 0.566 ;\n"
        "WaveLength = 1.54189e-10 ;\n"
    ).encode("ascii")
    return header.ljust(1022, b" ") + b"}\n" + binary


@pytest.fixture
def xeuss(tmp_path):
    folder = tmp_path / "XEUSS_Output"
    folder.mkdir()
    for index in (1, 4, 11):
        stem = f"sample_0_{index:05d}"
        (folder / f"{stem}.edf").write_bytes(edf_bytes())
        header = "#" * 80 + "\n"
        header += "# EDF_HeaderSize          2048\n# SampleDistance          0.566\n"
        header += "# title                   synthetic.edf\n" + "#" * 80 + "\n"
        header += "q(A-1)                    I(q)                      Sig(q)\n"
        rows = "".join(f"{q:.8g}    {i:.8g}    {sigma:.8g}\n" for q, i, sigma in CURVE)
        (folder / f"{stem}.dat").write_text(header + rows)
    return folder


@pytest.mark.parametrize("byte_order", ["LowByteFirst", "HighByteFirst"])
def test_edf_local_and_upload_preserve_pixels_and_orientation(tmp_path, byte_order):
    path = tmp_path / "detector.EDF"
    path.write_bytes(edf_bytes(byte_order=byte_order))
    assert guess_kind(path) == "image"
    np.testing.assert_array_equal(read_image(path), PIXELS)
    np.testing.assert_array_equal(read_image_bytes(path.read_bytes(), path.name), PIXELS)
    np.testing.assert_array_equal(
        read_array_bundle(path.read_bytes(), path.name)[path.stem], PIXELS
    )


def test_edf_opens_first_frame_without_combining_exposures(tmp_path):
    path = tmp_path / "frames.edf"
    path.write_bytes(edf_bytes() + edf_bytes(PIXELS + 100))
    np.testing.assert_array_equal(read_image(path), PIXELS)


@pytest.mark.parametrize("payload", [b"", b"This is not an EDF file", edf_bytes()[:-12]])
def test_bad_or_truncated_edf_has_a_catchable_error(tmp_path, payload):
    path = tmp_path / "broken.edf"
    path.write_bytes(payload)
    with pytest.raises(DataReadError, match="broken.edf"):
        read_image(path)
    with pytest.raises(DataReadError, match="broken.edf"):
        read_image_bytes(payload, path.name)


def test_xeuss_dat_retains_q_intensity_and_uncertainty(xeuss):
    path = xeuss / "sample_0_00001.dat"
    curve = read_curve(path)
    assert curve_columns(path) == ["q(A-1)", "I(q)", "Sig(q)"]
    assert (curve["x_name"], curve["y_name"]) == ("q(A-1)", "I(q)")
    np.testing.assert_array_equal(curve["x"], CURVE[:, 0])
    np.testing.assert_array_equal(curve["y"], CURVE[:, 1])
    np.testing.assert_array_equal(read_table(path), CURVE)
    np.testing.assert_array_equal(read_numeric_table(path.read_bytes(), path.name), CURVE)
    sigma = read_curve(path, y_column="Sig(q)")
    np.testing.assert_array_equal(sigma["y"], CURVE[:, 2])


def test_xeuss_pairs_are_discovered_without_opening_data(xeuss, monkeypatch):
    def no_read(*args, **kwargs):
        pytest.fail("Discovery must not open data files")

    with monkeypatch.context() as patch:
        patch.setattr(Path, "open", no_read)
        rows, truncated = find_files(xeuss)
        collected, capped = collect_files([xeuss])
        summary = classify_folder(xeuss)
    assert not truncated and not capped
    assert len(rows) == len(collected) == summary["data_files"] == 6
    assert {row["suffix"] for row in rows} == {".edf", ".dat"}


def test_data_selection_finds_both_formats_by_default(xeuss):
    app = AppTest.from_file(str(PAGES / "02_Data_Selection.py"), default_timeout=60)
    app.session_state["pyscattviz_search_roots_text"] = str(xeuss)
    app.session_state["pyscattviz_search_mode"] = "Files"
    app.run()
    next(button for button in app.button if button.label == "Search").click().run()
    assert not app.exception
    rows = app.session_state["pyscattviz_search_rows"]
    assert len(rows) == 6
    assert {row["suffix"] for row in rows} == {".edf", ".dat"}


def test_quick_plot_shows_xeuss_curves_and_detector_images(xeuss, monkeypatch):
    from pyscattviz.app.components import files

    files.cached_curve.clear()
    files.cached_image.clear()
    app = AppTest.from_file(str(PAGES / "08_Quick_Plot.py"), default_timeout=120)
    app.session_state["pyscattviz_dataset_paths"] = [str(xeuss)]
    with monkeypatch.context() as patch:

        def no_read(*args, **kwargs):
            pytest.fail("An unselected file must not be read")

        patch.setattr(files, "read_curve", no_read)
        patch.setattr(files, "read_image", no_read)
        app.run()
    assert not app.exception
    assert not app.get("plotly_chart")
    assert any("3 table" in item.value and "3 image" in item.value for item in app.success)

    choose_files(app, "quickplot_1d_files", 3)
    assert len(app.get("plotly_chart")) == 1
    open_tab(app, "qp_tab", "🌊 Stacked map")
    choose_files(app, "quickplot_stack_files", 3)
    assert len(app.get("plotly_chart")) == 1
    open_tab(app, "qp_tab", "🗺️ 2D images")
    choose_file(app, "quickplot_2d_file")
    assert not app.exception
    assert not app.error
    assert len(app.get("plotly_chart")) == 1
    assert any("Shape 5 × 6" in item.value for item in app.caption)


def test_a_bad_edf_does_not_prevent_plotting_other_files(xeuss):
    bad = xeuss / "broken.edf"
    bad.write_bytes(b"incomplete detector transfer")
    app = AppTest.from_file(str(PAGES / "08_Quick_Plot.py"), default_timeout=120)
    app.session_state["pyscattviz_dataset_paths"] = [str(xeuss)]
    app.session_state["quickplot_2d_file"] = str(bad)
    app.run()
    choose_files(app, "quickplot_1d_files", 1)
    assert not app.exception
    assert len(app.get("plotly_chart")) == 1  # the curves plot, the bad image or not

    open_tab(app, "qp_tab", "🗺️ 2D images")
    assert not app.exception
    assert any("broken.edf" in item.value for item in app.error)
    assert not app.get("plotly_chart")
    app.selectbox(key="quickplot_2d_file").set_value(str(xeuss / "sample_0_00001.edf")).run()
    assert not app.exception
    assert not app.error
    assert len(app.get("plotly_chart")) == 1


def test_studio_can_switch_from_demo_to_xeuss_uploads(xeuss, monkeypatch):
    import streamlit as st

    app = AppTest.from_file(str(PAGES / "10_Plotting_Studio.py"), default_timeout=120).run()
    assert not app.exception

    def upload(*args, **kwargs):
        suffix = ".edf" if kwargs["key"] in {"studio_2d_upload", "studio_3d_upload"} else ".dat"
        path = xeuss / f"sample_0_00001{suffix}"
        return SimpleNamespace(name=path.name, getvalue=path.read_bytes)

    monkeypatch.setattr(st, "file_uploader", upload)
    app.radio(key="studio_1d_source").set_value("Upload table").run()
    assert not app.exception
    assert app.selectbox(key="studio_1d_x").value == "q(A-1)"
    assert app.multiselect(key="studio_1d_y").options == ["I(q)", "Sig(q)"]
    app.multiselect(key="studio_1d_y").set_value(["I(q)"]).run()
    assert not app.exception

    open_tab(app, "studio_tab", "🗺️ 2D")
    app.radio(key="studio_2d_source").set_value("Upload array/image").run()
    assert not app.exception
    assert app.selectbox(key="studio_2d_array").value == "sample_0_00001"
    open_tab(app, "studio_tab", "⛰️ 3D")
    app.radio(key="studio_3d_source").set_value("Upload matrix").run()
    assert not app.exception
    assert app.selectbox(key="studio_3d_matrix").value == "sample_0_00001"

    open_tab(app, "studio_tab", "▦ Multi-axes")
    app.radio(key="studio_multi_source").set_value("Upload table").run()
    assert not app.exception
    assert app.selectbox(key="studio_multi_x").value == "q(A-1)"
    app.multiselect(key="studio_multi_y").set_value(["I(q)"]).run()
    assert not app.exception
    assert not app.error
