"""Tests of the document checks' gate (scripts/git-hooks/): which changes to finished documents need
the user's approval, approvals, and the reviewer, in a scratch git repo with a fake model."""

import subprocess
import sys
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parents[1] / "scripts/git-hooks"
sys.path.insert(0, str(HOOKS))

import approve_docs  # noqa: E402
import check_docs  # noqa: E402
import doc_changes  # noqa: E402

SRS = """\
# Requirements

- ID: REQ-FUNC-001
- Statement: The system shall export CSV.
- Acceptance Criteria: Every row is exported.

- ID: REQ-FUNC-002
- Statement: The system shall finish within 5 seconds.

Status: in progress, REQ-FUNC-001 done.
"""


def git(*args):
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A repo whose finished vision SRS is committed, with a model that passes everything."""
    monkeypatch.chdir(tmp_path)
    git("init", "-q", "-b", "main")
    git("config", "user.name", "Test User")
    git("config", "user.email", "test@example.com")
    (tmp_path / "docs").mkdir()
    (tmp_path / "CONTRIBUTING.md").write_text("the workflow\n")
    (tmp_path / "docs/vision_requirements.md").write_text(SRS)
    git("add", ".")
    git("commit", "-q", "-m", "init")
    prompts = tmp_path / "prompts"
    prompts.mkdir()
    monkeypatch.setenv("SETTINGS_DOC_CHECKS__LLM_COMMAND", f"sh -c 'cat > {prompts}/$$; echo VERDICT: PASS'")
    return tmp_path


def stage(repo, text):
    (repo / "docs/vision_requirements.md").write_text(text)
    git("add", "docs")


def test_changing_a_requirements_definition_needs_approval(repo):
    stage(repo, SRS.replace("within 5 seconds", "within 50 seconds"))
    assert doc_changes.staged_changed_ids() == {"docs/vision_requirements.md": {"REQ-FUNC-002": "changed"}}
    assert check_docs.main("commit") == 1


def test_removing_a_requirement_needs_approval(repo):
    stage(repo, SRS.replace("- ID: REQ-FUNC-002\n- Statement: The system shall finish within 5 seconds.\n\n", ""))
    assert doc_changes.staged_changed_ids() == {"docs/vision_requirements.md": {"REQ-FUNC-002": "removed"}}


def test_citing_lines_and_additions_go_to_the_reviewer_instead(repo):
    text = SRS.replace("REQ-FUNC-001 done.", "REQ-FUNC-001 and REQ-FUNC-002 done.")
    stage(repo, text + "\n- ID: REQ-FUNC-003\n- Statement: The system shall log exports.\n")
    assert doc_changes.staged_changed_ids() == {}
    assert check_docs.main("commit") == 0
    [prompt] = (repo / "prompts").iterdir()
    assert "Assume the author" in prompt.read_text()


def test_drafts_change_freely(repo):
    stage(repo, SRS + "\n➥ still a draft\n")
    git("commit", "-q", "--no-verify", "-m", "back to a draft")
    stage(repo, "➥ rewritten\n")
    assert doc_changes.staged_changed_ids() == {}
    assert check_docs.main("commit") == 0
    assert not list((repo / "prompts").iterdir())


def test_an_approval_lets_exactly_those_changes_through_and_is_used_up(repo):
    stage(repo, SRS.replace("within 5 seconds", "within 50 seconds"))
    doc_changes.approve("agreed with the client", doc_changes.staged_changed_ids())
    assert check_docs.main("commit") == 0
    message = repo / "msg"
    message.write_text("Relax the export limit\n")
    check_docs.main("trailer", str(message))
    assert "Docs-approved: agreed with the client (Test User <test@example.com>)" in message.read_text()
    git("commit", "-q", "--no-verify", "-F", str(message))
    check_docs.main("post-commit")
    assert not list(doc_changes.approvals_dir().glob("*.json"))


def test_an_edit_after_approving_needs_approving_again(repo):
    stage(repo, SRS.replace("within 5 seconds", "within 50 seconds"))
    doc_changes.approve("agreed", doc_changes.staged_changed_ids())
    stage(repo, SRS.replace("within 5 seconds", "within 500 seconds"))
    assert doc_changes.approval() is None
    assert check_docs.main("commit") == 1


def test_a_failing_reviewer_stops_the_commit_and_is_logged(repo, monkeypatch):
    monkeypatch.setenv("SETTINGS_DOC_CHECKS__LLM_COMMAND", "printf 'It narrows REQ-FUNC-001.\\nVERDICT: FAIL\\n'")
    # Outside REQ-FUNC-001's block, so no ID changes: only the reviewer can catch it
    stage(repo, SRS + "\nExports skip empty rows.\n")
    assert doc_changes.staged_changed_ids() == {}
    assert check_docs.main("commit") == 1
    [log] = Path(git("rev-parse", "--git-path", "doc-review").strip()).iterdir()
    assert '"verdict": "FAIL"' in log.read_text()


def test_accepted_decisions_need_approval_to_change(repo):
    path = repo / "docs/decisions/D-001-use-csv.md"
    path.parent.mkdir()
    path.write_text("---\nstatus: accepted\n---\n# D-001: Use CSV\n")
    git("add", ".")
    git("commit", "-q", "--no-verify", "-m", "decide")
    path.write_text("---\nstatus: superseded by D-002\n---\n# D-001: Use CSV\n")
    git("add", ".")
    assert doc_changes.staged_changed_ids() == {"docs/decisions/D-001-use-csv.md": {"D-001": "changed"}}


def test_approve_docs_needs_a_terminal(repo, monkeypatch):
    monkeypatch.setattr("sys.argv", ["approve_docs.py"])
    with pytest.raises(SystemExit, match="needs a terminal"):
        approve_docs.main()


def test_the_models_are_settings(monkeypatch):
    monkeypatch.delenv("SETTINGS_DOC_CHECKS__LLM_COMMAND", raising=False)
    monkeypatch.setenv("SETTINGS_DOC_CHECKS__REVIEW_MODEL", "a-review-model")
    assert check_docs.llm.command("review")[-2:] == ["-m", "a-review-model"]
    monkeypatch.setenv("SETTINGS_DOC_CHECKS__LLM_COMMAND", "claude -p")
    assert check_docs.llm.command("review") == ["claude", "-p"]
