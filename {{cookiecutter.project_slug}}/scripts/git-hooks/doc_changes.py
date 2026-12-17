"""What the staged changes do to the requirements, design and decision documents, and the user's
approvals of them. Shared by check_docs.py (the git hooks) and approve_docs.py (make approve-docs).

A document still being drafted (template guidance, ➥, left in it; a decision not yet accepted) can
change freely. Once finished, a change to an existing ID needs the user's approval:
  - an ID whose definition changes or goes: the block that starts with its "ID: <id>" line (the
    templates' format), up to the next blank line, ID line or heading, or the ID itself if the
    document has no such block for it. A line that only cites it, such as a status line, doesn't count.
  - an accepted decision record (docs/decisions/D-nnn-*.md) that changes at all, the D-nnn.
An approval is for the exact staged changes to docs/: it's named by their hash, so any later edit
needs approving again.
"""

import hashlib
import json
import re
import subprocess
from datetime import UTC, datetime
from pathlib import Path

GUIDANCE = "➥"
VISION = ["docs/vision_requirements.md", "docs/vision_design.md"]
PHASE_DOC = re.compile(r"docs/branches/[^/]+_(requirements|design)\.md")
DECISION = re.compile(r"docs/decisions/(D-\d{3})-[^/]+\.md")
DECISION_ID = re.compile(r"\bD-\d{3}\b")
# Requirements (REQ-<AREA>-<NNN>, as the SRS template has them, optionally -<version>), decisions
# (D-007), and the templates' design views (001-<title>) when they're written ID: 001-...
ID = re.compile(r"\b(?:REQ-[A-Z]+-\d{3}(?:-\d+)?|D-\d{3})\b")
ID_LINE = re.compile(r"^\s*(?:[-*]\s*)?\**ID\**\s*:\s*\**\s*(\S+?)\**\s*$")
ACCEPTED = re.compile(r"^status:\s*[\"']?accepted\b", re.MULTILINE | re.IGNORECASE)
# The documents' own files: the templates (vendored) and READMEs are not checked
DOCS_PATHSPEC = ["docs/", ":(exclude)docs/des_req_templates", ":(exclude,glob)docs/**/README.md"]


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True).stdout


def show(rev_path):
    """A file's content at a revision (":path" is the index), or None if it isn't there."""
    result = subprocess.run(["git", "show", rev_path], capture_output=True, text=True)
    return result.stdout if result.returncode == 0 else None


def is_doc(path):
    return path in VISION or bool(PHASE_DOC.fullmatch(path) or DECISION.fullmatch(path))


def finished(text, path=""):
    """A document with no template guidance left, or a decision record with status accepted."""
    if text is None:
        return False
    return bool(ACCEPTED.search(text)) if DECISION.fullmatch(path) else GUIDANCE not in text


def definitions(text):
    """{id: its definition block} for the IDs a document defines with an "ID: <id>" line."""
    blocks, current = {}, None
    for line in text.splitlines():
        if m := ID_LINE.match(line):
            current = m.group(1)
            blocks[current] = [line]
        elif current and (not line.strip() or line.lstrip().startswith("#")):
            current = None
        elif current:
            blocks[current].append(line)
    return {k: "\n".join(v).strip() for k, v in blocks.items()}


def changed_ids(path, old, new):
    """{id: "changed" | "removed"} for the existing IDs that a change to a finished document touches."""
    if not finished(old, path):
        return {}
    if m := DECISION.fullmatch(path):
        return {m.group(1): "removed" if new is None else "changed"} if new != old else {}
    new = new or ""
    old_defs, new_defs = definitions(old), definitions(new)
    found = {i: ("removed" if i not in new_defs else "changed") for i, d in old_defs.items() if new_defs.get(i) != d}
    # IDs without a definition block of their own: whether they're still there at all
    found |= {i: "removed" for i in set(ID.findall(old)) - set(ID.findall(new)) - set(old_defs)}
    return found


def staged_docs():
    """The document files the staged changes add, change or delete."""
    paths = git("diff", "--cached", "--name-only", "--no-renames", "--", *DOCS_PATHSPEC).split()
    return [p for p in paths if is_doc(p)]


def staged_changed_ids():
    """{path: {id: "changed" | "removed"}} for the staged changes to finished documents."""
    found = {}
    for path in staged_docs():
        if ids := changed_ids(path, show("HEAD:" + path), show(":" + path)):
            found[path] = ids
    return found


def staged_diff(color=False):
    return git(
        "diff",
        "--cached",
        "--no-renames",
        "--full-index",
        "--no-ext-diff",
        "--color=always" if color else "--no-color",
        "--",
        *DOCS_PATHSPEC,
    )


def approvals_dir():
    return Path(git("rev-parse", "--git-path", "doc-approvals").strip())


def approval_path():
    """Where the approval of the staged changes to docs/ is, or would be."""
    digest = hashlib.sha256(staged_diff().encode()).hexdigest()
    return approvals_dir() / f"{digest}.json"


def approval():
    """The user's approval of exactly the staged changes to docs/, or None."""
    path = approval_path()
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def approve(reason, ids):
    path = approval_path()
    path.parent.mkdir(exist_ok=True)
    user = f"{git('config', 'user.name').strip()} <{git('config', 'user.email').strip()}>"
    record = dict(reason=reason, by=user, time=datetime.now(UTC).isoformat(timespec="seconds"), ids=ids)
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return path


def describe(found):
    """Lines like "docs/vision_requirements.md: REQ-FUNC-003 (removed), REQ-PERF-001 (changed)"."""
    return [f"{path}: " + ", ".join(f"{i} ({how})" for i, how in sorted(ids.items())) for path, ids in found.items()]
