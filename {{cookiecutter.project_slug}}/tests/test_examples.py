"""Tests of the example cleaner and indexer: the shape of a test for a plugin. Copy one beside
the plugin's own test, and delete these once the examples are."""


def test_example_cleaner_strips_front_matter(load, tmp_path):
    cleaner = load("scripts/clean/_example.py")
    src, dst = tmp_path / "note.md", tmp_path / "out.md"
    src.write_text("---\ntitle: A note\n---\nThe text.\n", encoding="utf-8")
    cleaner.clean(src, dst)
    assert dst.read_text(encoding="utf-8") == "The text.\n"


def test_example_cleaner_leaves_notes_without_front_matter(load, tmp_path):
    cleaner = load("scripts/clean/_example.py")
    src, dst = tmp_path / "note.md", tmp_path / "out.md"
    src.write_text("Just text.\n", encoding="utf-8")
    cleaner.clean(src, dst)
    assert dst.read_text(encoding="utf-8") == "Just text.\n"


def test_example_indexer_counts_words_and_finds_title(load, tmp_path):
    indexer = load("scripts/index/_example_words.py")
    path = tmp_path / "note.md"
    path.write_text("\n# A title\n\nfour words of text\n", encoding="utf-8")
    assert indexer.row(path) == {"words": 7, "title": "A title"}
