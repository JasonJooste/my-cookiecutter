"""Tests of scripts/mounts.py that need no mounts: path completion at its prompts."""

from mounts import path_completer


def completions(complete, text):
    found, state = [], 0
    while (option := complete(text, state)) is not None:
        found.append(option)
        state += 1
    return found


def test_completes_directories_with_a_slash_and_files_without(tmp_path):
    (tmp_path / "diary").mkdir()
    (tmp_path / "diet.txt").write_text("")
    assert completions(path_completer(tmp_path), "di") == ["diary/", "diet.txt"]


def test_completes_inside_a_directory_keeping_what_was_typed(tmp_path):
    (tmp_path / "data/raw/photos").mkdir(parents=True)
    assert completions(path_completer(tmp_path), "data/raw/") == ["data/raw/photos/"]


def test_hides_hidden_entries_until_a_dot_is_typed(tmp_path):
    (tmp_path / ".mounts").mkdir()
    (tmp_path / "data").mkdir()
    assert completions(path_completer(tmp_path), "") == ["data/"]
    assert completions(path_completer(tmp_path), ".") == [".mounts/"]


def test_completes_absolute_paths_and_the_home_directory(tmp_path, monkeypatch):
    (tmp_path / "photos").mkdir()
    monkeypatch.setenv("HOME", str(tmp_path))
    assert completions(path_completer("/nowhere"), f"{tmp_path}/ph") == [f"{tmp_path}/photos/"]
    assert completions(path_completer("/nowhere"), "~/ph") == ["~/photos/"]
