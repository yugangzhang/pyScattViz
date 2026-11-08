"""Persistent mappings from NSLS-II paths to local or mounted folders, and
finding a proposal's folder on whichever machine pyScattViz runs on.

One proposal folder has a different path on every machine that reaches it::

    /nsls2/data/cms/proposals/2026-3/pass-321639            the beamline's own machines
    /mnt/data32/NSLSII_Data/nsls2_romote/cms_remote/2026-3/pass-321639   an SSHFS mount
    Z:\\cms\\proposals\\2026-3\\pass-321639                       RaiDrive on Windows

What they share is the tail from the cycle on, ``2026-3/pass-321639/…``,
and the beamline before it. :func:`resolve_path` finds the folder a path
names on this machine — as typed, through a registered mapping, or by that
tail under the beamline's proposals on the NSLS-II file system or under a
mount registered for it — so a path saved, pasted or recorded on one machine
works on the others.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path, PurePosixPath, PureWindowsPath

_WINDOWS_ROOT = re.compile(r"^(?:[A-Za-z]:[\\/]|\\\\)")
_CYCLE = re.compile(r"^\d{4}-\d+$")
_PROPOSAL = re.compile(r"^pass-\d+$", re.IGNORECASE)
_BEAMLINE = re.compile(r"^([a-z]{2,5})(?:[_-].*)?$")
#: Folder names on the way to a beamline's folder that are not a beamline.
_NOT_BEAMLINES = {"data", "mnt", "home", "media", "nsls", "users", "proposals", "remote", "share"}
#: The NSLS-II file system, where it is mounted as itself.
NSLS2_ROOT = "/nsls2/data"


def default_mapping_file() -> Path:
    """Return the per-user path-mapping file (which contains no credentials)."""

    config_root = os.environ.get("PYSCATTVIZ_CONFIG_DIR")
    folder = Path(config_root).expanduser() if config_root else Path.home() / ".pyscattviz"
    return folder / "path_mappings.json"


def normalize_remote_root(remote_root: str) -> str:
    """Normalize and validate an absolute POSIX-style remote path."""

    value = remote_root.strip().replace("\\", "/")
    if not value.startswith("/"):
        raise ValueError("Remote folder must start with / (for example /nsls2/data/...).")
    parts = PurePosixPath(value).parts
    if ".." in parts:
        raise ValueError("Remote folder cannot contain '..'.")
    return "/" + "/".join(parts[1:]) if len(parts) > 1 else "/"


def normalize_mapping(remote_root: str, local_root: str) -> dict:
    """Create a validated mapping record without touching the filesystem."""

    remote = normalize_remote_root(remote_root)
    local = local_root.strip()
    if not local:
        raise ValueError("Mounted/local folder is required.")
    return {"remote_root": remote, "local_root": local}


def add_path_mapping(mappings, remote_root: str, local_root: str) -> list[dict]:
    """Add or replace a remote-root mapping."""

    new_mapping = normalize_mapping(remote_root, local_root)
    result = [item for item in mappings if item.get("remote_root") != new_mapping["remote_root"]]
    result.append(new_mapping)
    return sorted(result, key=lambda item: item["remote_root"])


def load_path_mappings(config_file=None) -> list[dict]:
    """Load valid mappings, ignoring a missing or malformed configuration."""

    path = Path(config_file) if config_file else default_mapping_file()
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    mappings = []
    if not isinstance(payload, list):
        return mappings
    for item in payload:
        if not isinstance(item, dict):
            continue
        try:
            mappings = add_path_mapping(
                mappings, item.get("remote_root", ""), item.get("local_root", "")
            )
        except (AttributeError, ValueError):
            continue
    return mappings


def save_path_mappings(mappings, config_file=None) -> Path:
    """Persist mappings atomically; only paths, never passwords, are written."""

    path = Path(config_file) if config_file else default_mapping_file()
    validated = []
    for item in mappings:
        validated = add_path_mapping(validated, item["remote_root"], item["local_root"])
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(validated, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)
    return path


def translate_remote_path(remote_path: str, mappings) -> tuple[str, dict | None]:
    """Translate a pasted remote path through the longest matching mount root."""

    try:
        normalized = normalize_remote_root(remote_path)
    except ValueError:
        return remote_path, None

    candidates = sorted(mappings, key=lambda item: len(item.get("remote_root", "")), reverse=True)
    for item in candidates:
        try:
            remote_root = normalize_remote_root(item["remote_root"])
            local_root = item["local_root"].strip()
        except (KeyError, AttributeError, ValueError):
            continue
        if normalized != remote_root and not normalized.startswith(remote_root.rstrip("/") + "/"):
            continue
        relative = normalized[len(remote_root) :].lstrip("/")
        relative_parts = PurePosixPath(relative).parts if relative else ()
        if _WINDOWS_ROOT.match(local_root):
            translated = str(PureWindowsPath(local_root).joinpath(*relative_parts))
        else:
            translated = str(Path(local_root).expanduser().joinpath(*relative_parts))
        return translated, {"remote_root": remote_root, "local_root": local_root}
    return remote_path, None


# ---------------------------------------------------------------------------
# A proposal's folder on this machine
# ---------------------------------------------------------------------------


def _parts(path: str) -> list[str]:
    return [part for part in re.split(r"[\\/]+", path) if part]


def _is_absolute(path: str) -> bool:
    return path.startswith(("/", "~")) or bool(_WINDOWS_ROOT.match(path))


def proposal_location(path) -> tuple[str | None, tuple[str, ...]] | None:
    """``(beamline, tail)`` of a path inside an NSLS-II proposal, however it
    is reached — the tail runs from the cycle on (``("2026-3",
    "pass-321639", "experiments", …)``), the beamline is the folder before it
    (``cms``, ``cms_remote``, ``CMS``; None where the path does not say) — or
    None for a path that is not in a proposal."""
    parts = _parts(str(path).strip())
    for i in range(len(parts) - 1):
        if _CYCLE.match(parts[i]) and _PROPOSAL.match(parts[i + 1]):
            beamline = None
            for token in reversed(parts[:i]):
                found = _BEAMLINE.match(token.lower())
                if token.lower() == "proposals":
                    continue
                if found and found.group(1) not in _NOT_BEAMLINES:
                    beamline = found.group(1)
                break
            return beamline, tuple(parts[i:])
    return None


def _join(root: str, parts) -> str:
    if _WINDOWS_ROOT.match(root):
        return str(PureWindowsPath(root).joinpath(*parts))
    return str(Path(root).expanduser().joinpath(*parts))


def _candidates(beamline, tail, mappings):
    """``(path, via)`` where a proposal's *tail* may be on this machine."""
    beamlines = [beamline] if beamline else []
    for item in mappings:
        remote = str(item.get("remote_root", "")).rstrip("/")
        local = str(item.get("local_root", "")).strip()
        if not local:
            continue
        via = {"remote_root": remote, "local_root": local}
        # A mapping of one beamline's proposals: `/nsls2/data/cms/proposals` → `Z:\`.
        found = re.fullmatch(r"/nsls2/data/([^/]+)/proposals", remote)
        if found:
            if beamline in (None, found.group(1)):
                yield _join(local, tail), via
            continue
        # A mapping of the whole file system: `/nsls2/data` → a mount holding
        # `cms/proposals/`, or `cms_remote/` as SSHFS mounts are often named.
        if remote in ("/nsls2", NSLS2_ROOT):
            under = local if remote == NSLS2_ROOT else _join(local, ["data"])
            for name in beamlines:
                for sub in ([name, "proposals"], [f"{name}_remote"], [name]):
                    yield _join(under, sub + list(tail)), via
    for name in beamlines:
        canonical = f"{NSLS2_ROOT}/{name}/proposals/" + "/".join(tail)
        yield canonical, {"remote_root": NSLS2_ROOT, "local_root": NSLS2_ROOT}
        translated, mapping = translate_remote_path(canonical, mappings)
        if mapping is not None:
            yield translated, mapping


def resolve_path(path, mappings=None) -> tuple[str, dict | None]:
    """The folder or file *path* names, on this machine: ``(path, via)``.

    *path* as it is when it is here (*via* None); else translated through
    the mappings (:func:`translate_remote_path`); else, for a path in an
    NSLS-II proposal written on another machine, the same proposal folder
    found here — under ``/nsls2/data/<beamline>/proposals`` or a mount
    registered for it. *via* says what replaced what. Where it is nowhere,
    the translation (or *path*) is returned, for the caller to report.
    """
    text = str(path).strip()
    if not text or not _is_absolute(text):
        return text, None
    mappings = load_path_mappings() if mappings is None else list(mappings)
    if Path(text).expanduser().exists():
        return text, None
    translated, mapping = translate_remote_path(text, mappings)
    if mapping is not None and Path(translated).expanduser().exists():
        return translated, mapping
    location = proposal_location(text)
    if location is not None:
        for candidate, via in _candidates(*location, mappings):
            if candidate != text and Path(candidate).expanduser().exists():
                return candidate, via
    return translated, mapping
