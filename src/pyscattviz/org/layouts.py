"""How a data folder is read into frames: a small registry of layouts.

An org is made from a data folder by a *layout*, which reads the folder's
listings — never a file — into one row per reduced frame
(:data:`~pyscattviz.org.cms.FRAME_COLUMNS`). Every Org page works from that
table, so a new kind of folder needs a new layout and nothing else::

    detect_layout(root)                       # "cms", "products", "files" … or None
    frames = index(root, "cms")               # one row per reduced frame
    frames = index(root, "products", {"sample_pattern": r"^(?P<sample>.+?)_x"})

Four are built in:

``cms``       a CMS experiment, ``experiments/<name>/<folder>/<detector>/
              {raw,analysis}`` — the names say spot, angle, scan, and for an
              in-situ run its time, humidity and temperature
              (:mod:`pyscattviz.org.cms`)
``smi``       an SMI project's ``Results/`` — the names say group, sample,
              angle, spot, energy, arc, distance and scan; the raw frames of
              ``user_data/`` and the reduction's configs say how it was
              measured and reduced (:mod:`pyscattviz.org.smi`)
``products``  any folder holding the reduction's product folders
              (``cir_avg``, ``q_image``, ``qphi``, ``qc``, SMI's ``Cir_Avg``,
              ``Stitch_Data`` …) somewhere below it; what a name says is read
              with a regular expression whose named groups are the columns
              (``sample``, ``th``, ``x``, ``T_C``, ``RH``, ``elapsed_s`` …)
``files``     folders holding the product files themselves, without their
              product folders (``Cir_Avg_<frame>.csv`` … copied into
              ``SAXSData/<group>/`` and ``WAXSData/<group>/``, say); a
              folder named after a detector on the way is the detector

The options a layout takes are checked by :func:`check_options`, which is
also what an AI model's proposal (:func:`pyscattviz.org.ask.propose_source`)
has to pass before anything is built from it.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Mapping, Optional

import pandas as pd

from pyscattviz.org import cms, smi
from pyscattviz.products import (
    SCATTERING_PRODUCTS,
    _iter_product_files,
    product_folders,
    product_key_for_folder,
    stem_of,
)

# Columns a sample pattern may fill, and how each is read.
PATTERN_FIELDS: Dict[str, type] = {
    "sample": str,
    "pos": int,
    "x": float,
    "y": float,
    "th": float,
    "exposure_s": float,
    "scan": int,
    "frame": int,
    "index": int,
    "elapsed_s": float,
    "T_C": float,
    "RH": float,
}
KINDS = ("auto", "static", "insitu")
#: Folders below a ``products`` root searched for product folders, at most.
MAX_DEPTH = 4
MAX_FOLDERS = 5_000
#: Folders never searched for product folders: the raw frames beside a
#: reduction, and a proposal's ``assets/`` (Bluesky's store of raw detector
#: files — thousands of folders by detector and date, never a product).
NOT_SEARCHED = ("raw", "assets")


@dataclass(frozen=True)
class Layout:
    """One way of reading a data folder into frames.

    *detect* says whether a folder looks like this layout; *index* reads it
    (``(root, options) -> frames``); *progress*, when there is one, counts
    raw against reduced (``(root, options) -> table``); *describe*, when
    there is one, says how the folder was measured and reduced, for an org
    to keep (``(root, options, frames, base) -> dict``). *options* names
    each option it takes and says what it does.
    """

    key: str
    label: str
    description: str
    detect: Callable[[Path], bool]
    index: Callable[[Path, Mapping], pd.DataFrame]
    progress: Optional[Callable[[Path, Mapping], pd.DataFrame]] = None
    options: Mapping[str, str] = field(default_factory=dict)
    describe: Optional[Callable[..., dict]] = None


LAYOUTS: Dict[str, Layout] = {}


def register_layout(layout: Layout, *, overwrite: bool = False) -> Layout:
    """Add a layout. Detection tries layouts in the order registered."""
    if layout.key in LAYOUTS and not overwrite:
        raise ValueError(f"a layout {layout.key!r} is registered already")
    LAYOUTS[layout.key] = layout
    return layout


def get_layout(key: str) -> Layout:
    try:
        return LAYOUTS[key]
    except KeyError:
        raise KeyError(f"no layout {key!r}; there are {sorted(LAYOUTS)}") from None


def detect_layout(root) -> Optional[str]:
    """The first layout that recognises *root*, or None."""
    root = Path(root)
    if not root.is_dir():
        return None
    for layout in LAYOUTS.values():
        try:
            if layout.detect(root):
                return layout.key
        except OSError:
            continue
    return None


def check_options(key: str, options: Optional[Mapping] = None) -> dict:
    """*options* for layout *key*, checked: unknown names, a pattern that
    does not compile or names a column there is not, an unknown kind —
    each raises ValueError. Returns a clean copy."""
    layout = get_layout(key)
    options = dict(options or {})
    unknown = sorted(set(options) - set(layout.options))
    if unknown:
        raise ValueError(f"layout {key!r} takes {sorted(layout.options)}, not {unknown}")
    folders = options.get("folders")
    if folders is not None:
        if isinstance(folders, str) or not all(isinstance(f, str) for f in folders):
            raise ValueError("folders must be a list of folder names")
        options["folders"] = list(folders) or None
    pattern = options.get("sample_pattern")
    if pattern:
        try:
            compiled = re.compile(pattern)
        except re.error as exc:
            raise ValueError(f"sample_pattern does not compile: {exc}") from None
        extra = sorted(set(compiled.groupindex) - set(PATTERN_FIELDS))
        if extra:
            raise ValueError(f"sample_pattern names {extra}; it may name {sorted(PATTERN_FIELDS)}")
        if "sample" not in compiled.groupindex:
            raise ValueError("sample_pattern must have a (?P<sample>…) group")
    kind = options.get("kind")
    if kind is not None and kind not in KINDS:
        raise ValueError(f"kind must be one of {KINDS}, not {kind!r}")
    return {k: v for k, v in options.items() if v not in (None, "", [])}


def index(root, key: str, options: Optional[Mapping] = None) -> pd.DataFrame:
    """Every reduced frame under *root*, read by layout *key*."""
    return get_layout(key).index(Path(root), check_options(key, options))


def progress(root, key: str, options: Optional[Mapping] = None) -> pd.DataFrame:
    """Raw against reduced, per folder and detector (empty if the layout
    cannot tell)."""
    layout = get_layout(key)
    if layout.progress is None:
        return pd.DataFrame()
    return layout.progress(Path(root), check_options(key, options))


# ---------------------------------------------------------------------------
# cms
# ---------------------------------------------------------------------------


def _cms_index(root: Path, options: Mapping) -> pd.DataFrame:
    return cms.index_experiment(root, folders=options.get("folders"))


def _cms_progress(root: Path, options: Mapping) -> pd.DataFrame:
    table = cms.progress_table(root)
    folders = options.get("folders")
    return table[table["folder"].isin(folders)] if folders else table


register_layout(
    Layout(
        key="cms",
        label="CMS experiment",
        description="experiments/<name>/<folder>/<saxs|waxs|maxs…>/{raw,analysis/{cir_avg,"
        "q_image,qphi,qc,stitched}}; CMS frame names (spot, angle, scan; in situ "
        "the time, RH and T)",
        detect=lambda root: bool(cms.experiment_folders(root)),
        index=_cms_index,
        progress=_cms_progress,
        options={
            "folders": 'only these experiment folders (e.g. ["2_Humidity"]); default every one'
        },
    )
)


# ---------------------------------------------------------------------------
# products
# ---------------------------------------------------------------------------

# Frame columns ← pyScattViz's product keys.
_COLUMNS = {"raw": "stitched", "cir": "cir_avg", "qimg": "q_image", "qphi": "qphi", "qc": "qc"}
_REDUCED = ("cir", "qimg", "qphi")


def _subdirs(path: Path) -> List[Path]:
    try:
        with os.scandir(path) as entries:
            return sorted(
                Path(e.path) for e in entries if not e.name.startswith(".") and e.is_dir()
            )
    except OSError:
        return []


def product_homes(root, *, depth: int = MAX_DEPTH) -> List[Path]:
    """The folders at or below *root* that hold product folders, in order;
    one is not searched below."""
    found, level, seen = [], [Path(root)], 0
    for _ in range(depth + 1):
        following = []
        for folder in level:
            seen += 1
            if seen > MAX_FOLDERS:
                return found
            if product_folders(folder):
                found.append(folder)
                continue
            following += [
                p
                for p in _subdirs(folder)
                if product_key_for_folder(p.name) is None and p.name not in NOT_SEARCHED
            ]
        level = following
    return sorted(found)


def _where(home: Path, root: Path):
    """``(folder, det_folder, det_dir)`` of a product home: ``analysis/``
    belongs to the detector folder holding it."""
    det_dir = home.parent if home.name.lower() == "analysis" and home != root else home
    if det_dir == root:
        return root.name, root.name, det_dir
    folder = Path(os.path.relpath(det_dir.parent, root)).as_posix()
    return (root.name if folder == "." else folder), det_dir.name, det_dir


def _value(text, kind: type):
    try:
        return kind(float(text)) if kind is int else kind(text)
    except (TypeError, ValueError):
        return None


def parse_with(stem: str, pattern: Optional[re.Pattern], kind: str = "auto") -> dict:
    """What *stem* says: the named groups of *pattern* where it matches,
    else what :func:`cms.parse_frame` reads from it."""
    match = pattern.search(stem) if pattern is not None else None
    if match is None:
        row = cms.parse_frame(stem)
        row["matched"] = pattern is None
    else:
        row = dict(stem=stem, matched=True)
        for name, text in match.groupdict().items():
            if text is not None:
                row[name] = _value(text, PATTERN_FIELDS[name])
        row.setdefault("sample", stem)
        moving = any(row.get(k) is not None for k in ("index", "elapsed_s"))
        row["kind"] = "insitu" if moving else "static"
    if kind in ("static", "insitu"):
        row["kind"] = kind
    return row


def _read_stems(
    paths: Mapping[str, Mapping[str, str]],
    options: Mapping,
    parse=None,
    columns: Optional[Mapping[str, type]] = None,
) -> pd.DataFrame:
    """One row per frame of *paths* (``{stem: {column: path}}``) with a
    reduced product, without its folder and detector; *parse* reads a name
    (by default :func:`parse_with` and the options), filling *columns* too
    (``{name: type}``). The detector a name says is in ``det_token``."""
    columns = columns or {}
    if parse is None:
        pattern = re.compile(options["sample_pattern"]) if options.get("sample_pattern") else None
        kind = options.get("kind", "auto")

        def parse(stem):
            return parse_with(stem, pattern, kind)

    rows = []
    for stem, products in paths.items():
        if not any(products.get(c) for c in _REDUCED + ("qc",)):
            continue
        row = parse(stem)
        row.pop("matched", None)
        row.update({c: products.get(c) for c in _COLUMNS})
        row["stem"] = stem
        row["stitched"] = bool(products.get("raw")) and "stitched" in str(products["raw"]).lower()
        rows.append(row)
    keep = [c for c in cms.FRAME_COLUMNS if c not in ("folder", "det_folder", "det")]
    token = [] if "det_token" in columns else ["det_token"]
    frame = pd.DataFrame(rows, columns=keep + list(columns) + token)
    numeric = [c for c, t in {**PATTERN_FIELDS, **columns}.items() if t is not str]
    text = [c for c, t in columns.items() if t is str]
    return frame.astype({**{c: float for c in numeric}, **{c: object for c in text}})


def _home_frames(
    root: Path,
    home: Path,
    options: Mapping,
    parse=None,
    columns: Optional[Mapping[str, type]] = None,
) -> pd.DataFrame:
    """The reduced frames of one product home (:func:`_read_stems`)."""
    folder, det_folder, det_dir = _where(home, root)
    folders = product_folders(home)
    paths: Dict[str, Dict[str, str]] = {}
    for column, key in _COLUMNS.items():
        where = folders.get(key)
        if where is None:
            continue
        for name, path in _iter_product_files(where, SCATTERING_PRODUCTS[key]["patterns"]):
            paths.setdefault(stem_of(name), {}).setdefault(column, path)
    frame = _read_stems(paths, options, parse, columns)
    if "det_token" not in (columns or {}):
        frame = frame.drop(columns="det_token")
    frame.insert(0, "det", cms._detector(det_folder))
    frame.insert(0, "det_folder", det_folder)
    frame.insert(0, "folder", folder)
    return frame


def _homes(root: Path, options: Mapping) -> List[Path]:
    homes = product_homes(root)
    folders = options.get("folders")
    if folders:
        homes = [h for h in homes if _where(h, root)[0] in folders]
    return homes


def _products_index(
    root: Path, options: Mapping, parse=None, columns: Optional[Mapping[str, type]] = None
) -> pd.DataFrame:
    homes = _homes(root, options)
    parts = [_home_frames(root, h, options, parse, columns) for h in homes]
    parts = [p for p in parts if not p.empty]
    if not parts:
        return pd.DataFrame(columns=list(cms.FRAME_COLUMNS) + list(columns or {}))
    return cms.sort_frames(pd.concat(parts, ignore_index=True))


def _products_progress(root: Path, options: Mapping) -> pd.DataFrame:
    rows = []
    for home in _homes(root, options):
        folder, det_folder, det_dir = _where(home, root)
        found = product_folders(home)
        stems = {}
        for column, key in _COLUMNS.items():
            stems[column] = {stem_of(n) for n in cms._names(found[key])} if key in found else set()
        raw = [n for n in cms._names(det_dir / "raw") if re.search(r"\.tiff?$", n, re.I)]
        source = stems["raw"] or {stem_of(n) for n in raw}
        rows.append(
            dict(
                folder=folder,
                det_folder=det_folder,
                raw=len(raw),
                stitched=len(stems["raw"]),
                cir=len(stems["cir"]),
                qimg=len(stems["qimg"]),
                qphi=len(stems["qphi"]),
                qc=len(stems["qc"]),
                to_reduce=len(source - stems["cir"]),
                raw_changed=cms._mtime(det_dir / "raw"),
                reduced_changed=cms._mtime(found["cir_avg"]) if "cir_avg" in found else None,
            )
        )
    columns = [
        "folder",
        "det_folder",
        "raw",
        "stitched",
        *cms.PRODUCTS,
        "to_reduce",
        "raw_changed",
        "reduced_changed",
    ]
    return pd.DataFrame(rows, columns=columns)


# ---------------------------------------------------------------------------
# smi
# ---------------------------------------------------------------------------


def parse_name(stem: str) -> dict:
    """What a frame's name says: an SMI name read as one, any other as a
    CMS name (:func:`cms.parse_frame`) — sample, kind, spot, angle, scan …"""
    row = smi.parse_frame(stem)
    return row if row is not None else parse_with(stem, None)


_smi_parse = parse_name


def _smi_detect(root: Path) -> bool:
    """Product folders, the first names of one of them SMI frame names
    (``Mask/Stitch_Image`` holds the calibrant's check, named otherwise)."""
    for home in product_homes(root, depth=2)[:8]:
        for where in product_folders(home).values():
            names = sorted(cms._names(where))[:5]
            if any(smi.parse_frame(stem_of(n)) for n in names):
                return True
    return False


def _smi_index(root: Path, options: Mapping) -> pd.DataFrame:
    frames = _products_index(root, options, _smi_parse, smi.COLUMNS)
    frames["stitched"] = frames["arc_tag"].fillna("").str.upper().str.startswith("STITCH")
    return smi.with_raw(frames, smi.raw_frames(smi.project_dir(root)))


def _smi_progress(root: Path, options: Mapping) -> pd.DataFrame:
    """As for product folders, with the raw frames of ``user_data/``: each
    folder's raw frames, and its spots not reduced yet."""
    table = _products_progress(root, options)
    table = table[table["det_folder"].str.lower() != "mask"].reset_index(drop=True)
    project = smi.project_dir(root)
    if table.empty or project is None:
        return table
    frames, raw = _smi_index(root, options), smi.raw_frames(project)
    for i, row in table.iterrows():
        part = frames[
            (frames["folder"] == row["folder"]) & (frames["det_folder"] == row["det_folder"])
        ]
        mine = smi.raw_of(row["det_folder"], part, raw)
        table.at[i, "raw"] = len(mine)
        table.at[i, "to_reduce"] = smi.to_reduce(row["det_folder"], part, raw)
        if not mine.empty:
            table.at[i, "raw_changed"] = cms._mtime(Path(mine["path"].iloc[0]).parent)
    return table


def _smi_describe(root: Path, options: Mapping, frames=None, base=None) -> dict:
    return smi.describe(root, frames, base=base)


register_layout(
    Layout(
        key="smi",
        label="SMI project",
        description="an SMI project's Results/ (giwaxs, gisaxs, tsaxs … with cir_avg, "
        "q_image, qphi, qc); names read for group, sample, angle, spot, energy, arc, "
        "distance and scan — the group being the name's first field — and the raw "
        "frames of user_data/ and the reduction's configs kept with the org",
        detect=_smi_detect,
        index=_smi_index,
        progress=_smi_progress,
        options={"folders": "only these folders (as the Folder column shows them)"},
        describe=_smi_describe,
    )
)


register_layout(
    Layout(
        key="products",
        label="Product folders",
        description="any folder with the reduction's product folders (cir_avg, q_image, qphi, "
        "qc, stitched; SMI's Cir_Avg, Stitch_Data …) at or below it — the folder "
        "above each is its detector; names read by a regular expression",
        detect=lambda root: bool(product_homes(root, depth=2)),
        index=_products_index,
        progress=_products_progress,
        options={
            "sample_pattern": "a Python regular expression searched in each frame's name; its "
            "named groups fill the columns — (?P<sample>…) is required, and "
            f"may be joined by {', '.join(k for k in PATTERN_FIELDS if k != 'sample')}"
            ". Names it does not match are read as CMS names",
            "kind": "static (spots and angles), insitu (a run in time) or auto: insitu "
            "where the pattern finds an index or elapsed time",
            "folders": "only these folders (as the Folder column shows them)",
        },
    )
)


# ---------------------------------------------------------------------------
# files: the product files themselves, without their product folders
# ---------------------------------------------------------------------------

#: The reduced products a folder may hold itself — copied out of
#: ``analysis/cir_avg`` and the others, say — told apart by their names:
#: ``(frame column, name prefix, endings)``.
LOOSE_PRODUCTS = (
    ("cir", "cir_avg_", (".csv",)),
    ("qimg", "qimg_", (".npz", ".tif", ".tiff")),
    ("qphi", "qphi_", (".npz",)),
    ("qc", "qc_", (".png", ".jpg", ".jpeg")),
)
#: Folders looked in for product files before saying a folder is not one.
DETECT_FOLDERS = 200


def loose_product(name: str) -> Optional[str]:
    """The frame column a product file fills, by its name (``Cir_Avg_<frame>.csv``
    → ``"cir"``), or None."""
    low = name.lower()
    for column, prefix, endings in LOOSE_PRODUCTS:
        if low.startswith(prefix) and low.endswith(endings):
            return column
    return None


def _listing(folder: Path):
    """``(subfolder names, file names)`` of *folder*, one listing; empty where
    it cannot be read."""
    dirs, files = [], []
    try:
        with os.scandir(folder) as entries:
            for entry in entries:
                if entry.name.startswith("."):
                    continue
                try:
                    (dirs if entry.is_dir() else files).append(entry.name)
                except OSError:
                    continue
    except OSError:
        pass
    return sorted(dirs), files


def file_homes(
    root, *, depth: int = MAX_DEPTH, first: bool = False, limit: int = MAX_FOLDERS
) -> List[Path]:
    """The folders at or below *root* holding reduced product files
    themselves (``Cir_Avg_<frame>.csv`` …, not in a ``cir_avg/`` folder), in
    order. A product folder, ``raw/`` and ``assets/`` are not looked in;
    *first* stops at the first found, *limit* after that many folders."""
    found, level, seen = [], [Path(root)], 0
    for _ in range(depth + 1):
        following = []
        for folder in level:
            seen += 1
            if seen > limit:
                return sorted(found)
            dirs, files = _listing(folder)
            if any(loose_product(n) for n in files):
                found.append(folder)
                if first:
                    return found
            following += [
                folder / d
                for d in dirs
                if product_key_for_folder(d) is None and d not in NOT_SEARCHED
            ]
        level = following
    return sorted(found)


def _files_where(home: Path, root: Path):
    """``(folder, det_folder)`` of a folder of product files: the folder
    named after a detector on the way to it (``SAXSData``, ``saxs`` …), the
    nearest; the folder is the way without it (so that one sample's SAXS
    and WAXS frames share it). Without a detector folder the frames' names
    say the detector, and *det_folder* is None."""
    parts = home.relative_to(root).parts if home != root else ()
    for i in range(len(parts) - 1, -1, -1):
        if cms.DETECTOR_FOLDER_RE.match(parts[i]):
            rest = parts[:i] + parts[i + 1 :]
            return ("/".join(rest) or root.name), parts[i]
    if cms.DETECTOR_FOLDER_RE.match(root.name):
        return ("/".join(parts) or root.name), root.name
    return ("/".join(parts) or root.name), None


def _files_frames(root: Path, home: Path, options: Mapping) -> pd.DataFrame:
    folder, det_folder = _files_where(home, root)
    paths: Dict[str, Dict[str, str]] = {}
    for name in _listing(home)[1]:
        column = loose_product(name)
        if column is not None:
            paths.setdefault(stem_of(name), {}).setdefault(column, str(home / name))
    frame = _read_stems(paths, options)
    tokens = [t if isinstance(t, str) else None for t in frame.pop("det_token")]
    dets = [det_folder or t or home.name for t in tokens]
    # The detector is what the name says (``maxs`` in ``WAXSData/``), so that
    # one detector is called the same in every org; else the folder's.
    frame.insert(0, "det", [cms._detector(t or d) for t, d in zip(tokens, dets)])
    frame.insert(0, "det_folder", dets)
    frame.insert(0, "folder", folder)
    return frame


def _files_index(root: Path, options: Mapping) -> pd.DataFrame:
    folders = options.get("folders")
    parts = []
    for home in file_homes(root):
        if folders and _files_where(home, root)[0] not in folders:
            continue
        part = _files_frames(root, home, options)
        if not part.empty:
            parts.append(part)
    if not parts:
        return pd.DataFrame(columns=list(cms.FRAME_COLUMNS))
    return cms.sort_frames(pd.concat(parts, ignore_index=True))


def _files_progress(root: Path, options: Mapping) -> pd.DataFrame:
    """The reduced frames per folder and detector; the raw frames were not
    copied with them, so none is waiting to be reduced as far as one can tell."""
    frames = _files_index(root, options)
    columns = ["folder", "det_folder", "raw", "stitched", *cms.PRODUCTS]
    columns += ["to_reduce", "raw_changed", "reduced_changed"]
    if frames.empty:
        return pd.DataFrame(columns=columns)
    groups = frames.groupby(["folder", "det_folder"], sort=False)
    table = groups[list(cms.PRODUCTS)].count().reset_index()
    for column in ("raw", "stitched", "to_reduce"):
        table[column] = 0
    table["raw_changed"] = None
    table["reduced_changed"] = [
        cms._mtime(Path(paths.dropna().iloc[0]).parent) if paths.notna().any() else None
        for _, paths in groups["cir"]
    ]
    return table[columns]


register_layout(
    Layout(
        key="files",
        label="Product files",
        description="folders holding the reduction's product files themselves "
        "(Cir_Avg_<frame>.csv, qimg_<frame>.npz, qphi_<frame>.npz, qc_<frame>.png — "
        "copied out of analysis/, say, into SAXSData/<group>/ and WAXSData/<group>/); a "
        "folder named after a detector on the way (saxs, waxs, maxs, SAXSData …) is the "
        "detector, the way without it the folder; names read as CMS names or by a "
        "regular expression",
        detect=lambda root: bool(file_homes(root, first=True, limit=DETECT_FOLDERS)),
        index=_files_index,
        progress=_files_progress,
        options={
            "sample_pattern": "a Python regular expression searched in each frame's name; its "
            "named groups fill the columns — (?P<sample>…) is required, and "
            f"may be joined by {', '.join(k for k in PATTERN_FIELDS if k != 'sample')}"
            ". Names it does not match are read as CMS names",
            "kind": "static (spots and angles), insitu (a run in time) or auto: insitu "
            "where the pattern finds an index or elapsed time",
            "folders": "only these folders (as the Folder column shows them)",
        },
    )
)


# ---------------------------------------------------------------------------
# A folder, for a reader (an AI model, a person)
# ---------------------------------------------------------------------------


def describe_tree(root, *, depth: int = 5, examples: int = 4, max_lines: int = 300) -> str:
    """The folders under *root*, how many files each holds, and a few of
    their names — what a model is shown to propose a layout. Names only."""
    root = Path(root)
    lines: List[str] = [f"{root.name}/"]

    def walk(folder: Path, level: int) -> None:
        if len(lines) >= max_lines:
            return
        try:
            with os.scandir(folder) as entries:
                items = [(e.name, e.is_dir()) for e in entries if not e.name.startswith(".")]
        except OSError:
            return
        dirs = sorted(n for n, is_dir in items if is_dir)
        files = sorted(n for n, is_dir in items if not is_dir)
        pad = "  " * level
        if files:
            shown = files if len(files) <= examples else files[: examples - 1] + ["…"] + files[-1:]
            lines.append(f"{pad}[{len(files)} files] " + " | ".join(shown))
        for name in dirs:
            if len(lines) >= max_lines:
                lines.append(f"{pad}… (more left out)")
                return
            lines.append(f"{pad}{name}/")
            if level < depth:
                walk(folder / name, level + 1)

    walk(root, 1)
    return "\n".join(lines[:max_lines])


__all__ = [
    "Layout",
    "LAYOUTS",
    "PATTERN_FIELDS",
    "KINDS",
    "register_layout",
    "get_layout",
    "detect_layout",
    "check_options",
    "index",
    "progress",
    "product_homes",
    "file_homes",
    "loose_product",
    "LOOSE_PRODUCTS",
    "parse_name",
    "NOT_SEARCHED",
    "parse_with",
    "describe_tree",
]
