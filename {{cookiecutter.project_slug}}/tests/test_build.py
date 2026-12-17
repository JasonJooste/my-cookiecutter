"""Tests of the template's build steps, build_clean.py and build_external.py, in a scratch tree."""

import csv

import pytest

import build_clean
import build_external

CLEANER = """
PATTERNS = ["notes/*.md", "external/feed/*.txt"]

def clean(src, dst):
    dst.write_text(src.read_text().upper())
"""


@pytest.fixture
def tree(tmp_path, monkeypatch):
    """data/raw/, data/external/ and data/interim/clean/ in tmp_path, with one cleaner and no mounts."""
    raw, external, clean, cleaners = (tmp_path / d for d in ["raw", "external", "clean", "cleaners"])
    for d in [raw / "notes", external / "feed", cleaners]:
        d.mkdir(parents=True)
    (cleaners / "upper.py").write_text(CLEANER)
    (raw / "notes/a.md").write_text("note")
    (raw / "photo.jpg").write_text("jpg")
    (external / "feed/b.txt").write_text("feed")
    for name, value in [
        ("RAW", raw),
        ("EXTERNAL", external),
        ("CLEAN", clean),
        ("CLEANERS", cleaners),
        ("SOURCES", clean / ".sources.csv"),
        ("unmounted", lambda: []),
    ]:
        monkeypatch.setattr(build_clean, name, value)
    monkeypatch.setattr("sys.argv", ["build_clean.py"])
    return tmp_path


def sources(clean):
    with (clean / ".sources.csv").open(newline="") as f:
        return {r["file"]: (r["source"], r["cleaner"]) for r in csv.DictReader(f)}


def test_cleans_claimed_files_and_links_the_rest(tree):
    build_clean.main()
    clean = tree / "clean"
    assert (clean / "notes/a.md").read_text() == "NOTE"
    assert not (clean / "notes/a.md").is_symlink()
    assert (clean / "photo.jpg").is_symlink() and (clean / "photo.jpg").read_text() == "jpg"
    assert sources(clean) == {
        "data/interim/clean/notes/a.md": ("data/raw/notes/a.md", "upper"),
        "data/interim/clean/photo.jpg": ("data/raw/photo.jpg", ""),
        "data/interim/clean/external/feed/b.txt": ("data/external/feed/b.txt", "upper"),
    }


def test_downloads_are_cleaned_into_clean_external(tree):
    build_clean.main()
    assert (tree / "clean/external/feed/b.txt").read_text() == "FEED"


def test_prunes_what_the_sources_no_longer_have(tree):
    build_clean.main()
    (tree / "raw/photo.jpg").unlink()
    (tree / "external/feed/b.txt").unlink()
    build_clean.main()
    assert not (tree / "clean/photo.jpg").is_symlink()
    assert not (tree / "clean/external").exists()


def test_refuses_raw_external(tree):
    (tree / "raw/external").mkdir()
    with pytest.raises(SystemExit, match="clash"):
        build_clean.main()


@pytest.fixture
def downloads(tmp_path, monkeypatch):
    """data/external/ and a sources directory in tmp_path."""
    external, sources = tmp_path / "external", tmp_path / "download"
    sources.mkdir()
    monkeypatch.setattr(build_external, "EXTERNAL", external)
    monkeypatch.setattr(build_external, "SOURCES", sources)
    monkeypatch.setattr("sys.argv", ["build_external.py"])
    return sources, external


def test_downloads_each_source_once(downloads):
    sources, external = downloads
    (sources / "feed.py").write_text(
        "import pathlib\n"
        "def download(dst):\n"
        "    count = pathlib.Path(__file__).with_name('count')\n"
        "    count.write_text(str(int(count.read_text() or 0) + 1) if count.exists() else '1')\n"
        "    (dst / 'b.txt').write_text('feed')\n"
    )
    build_external.main()
    build_external.main()
    assert (external / "feed/b.txt").read_text() == "feed"
    assert (sources / "count").read_text() == "1"


def test_failed_download_leaves_nothing(downloads):
    sources, external = downloads
    (sources / "broken.py").write_text("def download(dst):\n    (dst / 'half').write_text('x')\n    raise OSError\n")
    with pytest.raises(SystemExit, match="1 failed: broken"):
        build_external.main()
    assert list(external.iterdir()) == []
