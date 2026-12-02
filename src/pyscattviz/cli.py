"""Command-line launcher for the local pyScattViz web application."""

from __future__ import annotations

import argparse
import importlib.util
import os
import subprocess
import sys
from importlib.resources import files
from pathlib import Path

from pyscattviz.app.auth import PASSWORD_ENV
from pyscattviz.org.ask import ASK_ENV
from pyscattviz.org.store import ORG_ENV

# Pages were renumbered with zero-padded prefixes in 0.7.0 so the sidebar stays
# in order past nine pages. Upgrading a clone in place does not remove the old
# files from its ``build/lib`` directory, setuptools folds them back into the
# new wheel, and Streamlit then refuses to start at all:
#
#   StreamlitAPIException: Multiple Pages specified with URL pathname
#   Data_Sources_and_Mounts. URL pathnames must be unique.
#
# The crash happens inside Streamlit before any of our code runs, so a warning
# is no use — the stale files have to go before Streamlit is launched. These are
# the exact names shipped up to 0.7.0; nothing else is touched.
LEGACY_PAGE_FILES = (
    "1_Data_Sources_and_Mounts.py",
    "2_File_Selection.py",
    "3_GISAXS_Explorer.py",
    "4_GIWAXS_Explorer.py",
    "5_Transmission_SAXS.py",
    "6_Transmission_WAXS.py",
    "7_Publication_Plot.py",
    "8_Plotting_Studio.py",
)


def remove_legacy_pages(pages_dir: Path) -> list[str]:
    """Delete pages left behind by a version before 0.7.0.

    Only the exact filenames :data:`LEGACY_PAGE_FILES` are removed, and only
    from the installed package's own ``pages`` folder. Returns the names that
    were removed so the caller can report them.
    """

    removed: list[str] = []
    for name in LEGACY_PAGE_FILES:
        stale = pages_dir / name
        try:
            if not stale.is_file():
                continue
            stale.unlink()
        except OSError:
            continue
        removed.append(name)
        # A stale .pyc would not confuse Streamlit, but leaving it behind is
        # untidy and confuses anyone reading the folder afterwards.
        for cached in (pages_dir / "__pycache__").glob(f"{stale.stem}.*.pyc"):
            try:
                cached.unlink()
            except OSError:
                pass
    return removed


def _repair_installation(pages_dir: Path) -> None:
    removed = remove_legacy_pages(pages_dir)
    if not removed:
        return
    print(
        "pyScattViz: removed "
        f"{len(removed)} page file(s) left over from a version before 0.7.0 "
        f"({', '.join(removed)}).\n"
        "They came from a stale build folder in the repository. To stop it "
        "happening again, delete that folder before the next upgrade:\n"
        "  Windows:      Remove-Item -Recurse -Force build\n"
        "  macOS/Linux:  rm -rf build",
        file=sys.stderr,
    )


def sibling_pydataorg(here: Path | None = None) -> Path | None:
    """A pyDataOrg clone beside this pyScattViz clone, when pyDataOrg is not
    installed: the Org pages can use it from there.

    Only for a clone (``Repos/pyScattViz`` beside ``Repos/pyDataOrg``); an
    installed pyScattViz uses an installed pyDataOrg (``pyScattViz[org]``).
    """

    if importlib.util.find_spec("pyDataOrg") is not None:
        return None
    clone = Path(here or __file__).resolve().parents[2]
    candidate = clone.parent / "pyDataOrg"
    if (clone / "pyproject.toml").is_file() and (candidate / "pyDataOrg" / "__init__.py").is_file():
        return candidate
    return None


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="pyscattviz",
        description="Launch pyScattViz in a local web browser.",
    )
    parser.add_argument("--port", type=int, default=8501)
    parser.add_argument(
        "--address",
        default="127.0.0.1",
        help="Listening address (default: local computer only).",
    )
    parser.add_argument(
        "--password",
        default=None,
        help=(
            "Ask for this password before showing any page. Also read from the "
            "PYSCATTVIZ_PASSWORD environment variable; default: no password."
        ),
    )
    parser.add_argument(
        "--org",
        default=None,
        help=(
            "Open this org on the Org pages: its .json file, or the folder it is "
            "kept in (<proposal>/Org)."
        ),
    )
    parser.add_argument(
        "--ask",
        action="store_true",
        help=(
            "Turn Ask AI on behind a password too. A model bills the account "
            "running this server, for everyone who can log in."
        ),
    )
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    org = Path(args.org).expanduser().resolve() if args.org else None
    if org is not None and not org.exists():
        parser.error(f"--org: no file or folder {org}")

    home = files("pyscattviz.app").joinpath("Home.py")
    _repair_installation(Path(str(home)).parent / "pages")
    command = [
        sys.executable,
        "-m",
        "streamlit",
        "run",
        str(home),
        "--server.headless=true",
        f"--server.port={args.port}",
        f"--server.address={args.address}",
        "--browser.gatherUsageStats=false",
        # Every page re-asserts its widgets' values through st.session_state so
        # they survive a page change (app/state.py); that is deliberate, so
        # Streamlit's "default value but also set via the Session State API"
        # warning would only be noise.
        "--global.disableWidgetStateDuplicationWarning=true",
    ]
    environment = os.environ.copy()
    environment.setdefault("MPLBACKEND", "Agg")
    if args.password is not None:
        # Through the environment, not Streamlit's argv, so the long-running
        # server process does not show the password in `ps`.
        environment[PASSWORD_ENV] = args.password
    if org is not None:
        environment[ORG_ENV] = str(org)
    if args.ask:
        environment[ASK_ENV] = "on"
    sibling = sibling_pydataorg()
    if sibling is not None:
        environment["PYTHONPATH"] = os.pathsep.join(
            p for p in (str(sibling), environment.get("PYTHONPATH", "")) if p
        )
    try:
        return_code = subprocess.call(command, env=environment)
    except KeyboardInterrupt:
        return
    raise SystemExit(return_code)
