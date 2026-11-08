import json

from pyscattviz.data_sources import (
    add_path_mapping,
    load_path_mappings,
    save_path_mappings,
    translate_remote_path,
)

REMOTE_ROOT = "/nsls2/data/smi/proposals"


def test_remote_path_maps_to_windows_drive():
    mappings = add_path_mapping([], REMOTE_ROOT, "Z:\\")
    translated, mapping = translate_remote_path(
        REMOTE_ROOT + "/2026-2/pass-123456/projects/myproject", mappings
    )
    assert translated == r"Z:\2026-2\pass-123456\projects\myproject"
    assert mapping["remote_root"] == REMOTE_ROOT


def test_remote_path_maps_to_posix_mount(tmp_path):
    mappings = add_path_mapping([], REMOTE_ROOT, str(tmp_path))
    translated, _mapping = translate_remote_path(REMOTE_ROOT + "/2026-2/pass-123456", mappings)
    assert translated == str(tmp_path / "2026-2" / "pass-123456")


def test_longest_mapping_wins():
    mappings = add_path_mapping([], "/nsls2/data", "/broad")
    mappings = add_path_mapping(mappings, REMOTE_ROOT, "/proposals")
    translated, _mapping = translate_remote_path(REMOTE_ROOT + "/2026-2", mappings)
    assert translated == "/proposals/2026-2"


def test_mapping_round_trip(tmp_path):
    config = tmp_path / "mapping.json"
    mappings = add_path_mapping([], REMOTE_ROOT, "/mounted")
    assert save_path_mappings(mappings, config) == config
    assert load_path_mappings(config) == mappings
    assert json.loads(config.read_text())[0]["remote_root"] == REMOTE_ROOT


# ---------------------------------------------------------------------------
# One proposal folder, reached from different machines
# ---------------------------------------------------------------------------

TAIL = ("2026-3", "pass-321639", "experiments", "OGang")


def _folder(root, *parts):
    folder = root.joinpath(*parts)
    folder.mkdir(parents=True)
    return folder


def test_a_proposal_path_is_recognised_however_it_is_mounted():
    from pyscattviz.data_sources import proposal_location

    for path in (
        "/nsls2/data/cms/proposals/2026-3/pass-321639/experiments/OGang",
        "/mnt/data32/NSLSII_Data/nsls2_romote/cms_remote/2026-3/pass-321639/experiments/OGang",
        r"Z:\CMS\proposals\2026-3\pass-321639\experiments\OGang",
    ):
        assert proposal_location(path) == ("cms", TAIL), path
    assert proposal_location(r"Z:\2026-3\pass-321639") == (None, TAIL[:2])
    assert proposal_location("/home/me/data/giwaxs") is None


def test_a_beamline_path_is_found_under_a_mount_of_the_whole_file_system(tmp_path):
    """softbio-titan: `/nsls2/data` mounted as `.../nsls2_romote/<beamline>_remote`."""
    from pyscattviz.data_sources import resolve_path

    mount = tmp_path / "nsls2_romote"
    there = _folder(mount, "cms_remote", *TAIL)
    mappings = [{"remote_root": "/nsls2/data", "local_root": str(mount)}]
    for path in (
        "/nsls2/data/cms/proposals/2026-3/pass-321639/experiments/OGang",
        r"Z:\cms\proposals\2026-3\pass-321639\experiments\OGang",
    ):
        found, via = resolve_path(path, mappings)
        assert found == str(there) and via["local_root"] == str(mount), path


def test_a_path_saved_on_a_mount_is_found_on_the_beamline_machine(tmp_path, monkeypatch):
    """An org opened on titan, then on a machine where /nsls2 is itself."""
    from pyscattviz import data_sources

    monkeypatch.setattr(data_sources, "NSLS2_ROOT", str(tmp_path / "nsls2" / "data"))
    there = _folder(tmp_path / "nsls2" / "data", "cms", "proposals", *TAIL)
    found, via = data_sources.resolve_path(
        "/mnt/other_machine/nsls2_romote/cms_remote/2026-3/pass-321639/experiments/OGang", []
    )
    assert found == str(there) and via is not None


def test_a_drive_without_the_beamline_in_its_path_uses_the_beamline_mapping(tmp_path):
    from pyscattviz.data_sources import resolve_path

    drive = tmp_path / "smi_drive"
    there = _folder(drive, "2026-3", "pass-321337", "projects", "QYu")
    mappings = [{"remote_root": "/nsls2/data/smi/proposals", "local_root": str(drive)}]
    found, _ = resolve_path(r"Z:\2026-3\pass-321337\projects\QYu", mappings)
    assert found == str(there)


def test_a_path_that_is_here_or_relative_is_left_alone(tmp_path):
    from pyscattviz.data_sources import resolve_path

    mappings = [{"remote_root": "/nsls2/data", "local_root": str(tmp_path / "elsewhere")}]
    assert resolve_path(str(tmp_path), mappings) == (str(tmp_path), None)
    assert resolve_path("giwaxs/cir_avg", mappings) == ("giwaxs/cir_avg", None)
    # Nowhere: the mapping's translation, for the page to report as unavailable.
    missing = "/nsls2/data/cms/proposals/2026-3/pass-000001"
    found, via = resolve_path(missing, mappings)
    assert found == str(tmp_path / "elsewhere" / "cms" / "proposals" / "2026-3" / "pass-000001")
    assert via["remote_root"] == "/nsls2/data"


def test_recent_orgs_opened_through_another_mount_are_found_here(tmp_path, monkeypatch):
    from pyscattviz import data_sources
    from pyscattviz.org import store

    monkeypatch.setattr(data_sources, "NSLS2_ROOT", str(tmp_path / "nsls2" / "data"))
    org = _folder(tmp_path / "nsls2" / "data", "cms", "proposals", "2026-3", "pass-321639", "Org")
    (org / "OGang.json").write_text("{}")
    store._recent_file().parent.mkdir(parents=True, exist_ok=True)
    store._recent_file().write_text(
        '["/mnt/x/cms_remote/2026-3/pass-321639/Org/OGang.json", "/gone/Org/x.json"]'
    )
    assert store.recent() == [str(org / "OGang.json")]
