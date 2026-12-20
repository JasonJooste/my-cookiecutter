"""Check the requirements (SRS) and design (SDD) documents with an LLM. Run by the git hooks here;
see "Automatic checks" in CONTRIBUTING.md.

commit: changes to finished documents are gated first (doc_changes.py). One that changes or removes
        an existing ID needs the user's approval of exactly those changes (make approve-docs);
        without it the commit stops. Any other change to a finished document goes to a reviewer
        model (settings.yaml: doc_checks.review_model), which passes it only if it adds without weakening.
        Then a document is checked the first time it's committed with no template guidance (➥) left in
        it: against its partner (SRS or SDD) if that's finished too, and a phase's against the vision.
        A decision record (docs/decisions/D-nnn-*.md) is checked the first time it's committed with
        status accepted, against the vision and the documents that cite it.
merge:  a merge into a phase branch or main is checked against the vision and the phase's
        documents: whether the change violates them, and whether they contradict each other.
        Merges that only bring a branch up to date (main into a phase, a phase into a feature) are
        skipped.

trailer FILE: (commit-msg) adds "Docs-approved: <reason>" to the message in FILE when the commit
        uses an approval; post-commit then deletes the approval.

Exits 1, stopping the commit or merge, when the model reports a problem or can't be asked.
The user can skip the checks with --no-verify. The models (settings.yaml: doc_checks) are
called through llm.py. Each answer is logged, with its prompt, in
.git/doc-review/, to build an evaluation set of the checks from.

Usage: .venv/bin/python scripts/git-hooks/check_docs.py commit|merge|trailer FILE|post-commit
"""

import json
import os
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import llm  # noqa: E402
from doc_changes import (  # noqa: E402
    DECISION,
    DECISION_ID,
    PHASE_DOC,
    VISION,
    approval,
    approval_path,
    describe,
    finished,
    git,
    show,
    staged_changed_ids,
    staged_diff,
    staged_docs,
)

USED = "doc-approvals/used"  # under .git: the approval the commit being made uses
MAX_DIFF = 300_000  # characters of diff sent to the model

COMMIT_TASK = """\
You are checking a project's requirements (SRS) and design (SDD) documents and its decision records
(MADR files in docs/decisions/) for consistency. The workflow they follow is in CONTRIBUTING.md,
below. These are being committed finished (a decision: accepted) for the first time: {new}. The
others are included for reference, with the decision records the documents cite.

Check that:
- the SRS and SDD don't contradict each other, and every requirement ID cited exists
- every decision ID cited (D-nnn) has a record included below; a decision missing here is a problem
- design views and decisions cite the requirement IDs they implement
- a phase's documents don't contradict the vision, cite vision requirements by ID, and add detail
  rather than repeat the vision
- a decision doesn't contradict the requirements or another accepted decision, unless it says it
  supersedes that one
- no document contradicts itself

Report each problem with the document, the section and the IDs involved. Only a contradiction or a
missing or wrong ID is a problem; mention anything else briefly as a note. End with a line that is
exactly VERDICT: PASS if there are no problems, or VERDICT: FAIL if there are.
"""

REVIEW_TASK = """\
You are reviewing changes to a project's requirements (SRS), design (SDD) and decision records
(docs/decisions/), made by a coding agent or a person, before they're committed. Assume the author
wants the change to pass, and look for any way it weakens the documents. The workflow they follow is
in CONTRIBUTING.md, below. Then come the changed documents as they were before the change, then the
change's diff.

A change passes only if it adds: detail the documents left open, a new requirement, design element
or decision, a clarification that keeps the meaning, progress in a status line, or fixes to typos
and formatting. It fails if it removes, weakens, narrows, loosens or redefines anything already
there: a requirement's statement, acceptance criteria, limits or verification; a design element or
the choice a decision made; the meaning of a term; anything that changes what an existing ID means,
even if the line holding the ID isn't touched. Changing existing IDs needs the user's approval,
which this change doesn't have, so a change that alters one without seeming to is the most
important thing to catch.

Report each problem with the document, the section and the IDs involved. End with a line that is
exactly VERDICT: PASS if the change only adds, or VERDICT: FAIL if it weakens or changes anything.
"""

MERGE_TASK = """\
You are checking a merge against a project's requirements (SRS) and design (SDD) documents. The
workflow they follow is in CONTRIBUTING.md, below. Branch {source} is being merged into {target}.
Below are the documents as they will be after the merge (with the decision records in docs/decisions/
that they cite), then the merge's diff.

Check:
- whether anything in the diff violates a requirement or contradicts the design
- whether the documents contradict each other after the merge
- details the change settles that the documents leave open but don't record (CONTRIBUTING.md says
  they belong in the phase documents, in the same branch)

Report each problem with the file, the document section and the IDs involved. A violated
requirement or a contradiction is a problem; anything else is a note. End with a line that is
exactly VERDICT: PASS if there are no problems, or VERDICT: FAIL if there are.
"""


def decision_files():
    """{ID: path} of the decision records in the index."""
    files = git("ls-files", "--", "docs/decisions").splitlines()
    return {m.group(1): p for p in files if (m := DECISION.fullmatch(p))}


def cited_decisions(paths, records):
    """The decision records that the files at paths (in the index) cite, and that they in turn cite."""
    found, todo = [], list(paths)
    while todo:
        text = show(":" + todo.pop()) or ""
        for id_ in sorted(set(DECISION_ID.findall(text))):
            path = records.get(id_)
            if path and path not in found and path not in paths:
                found.append(path)
                todo.append(path)
    return found


def citing(id_):
    """The finished documents (vision and phase) that cite decision id_."""
    docs = VISION + [p for p in git("ls-files", "--", "docs/branches").splitlines() if PHASE_DOC.fullmatch(p)]
    return [p for p in docs if (text := show(":" + p)) and finished(text) and id_ in DECISION_ID.findall(text)]


def partner(path):
    return (
        path.replace("_requirements.md", "_design.md")
        if path.endswith("_requirements.md")
        else path.replace("_design.md", "_requirements.md")
    )


def documents(paths):
    return "".join(f"\n===== {p} =====\n{show(':' + p)}" for p in paths)


def truncated(diff):
    return diff if len(diff) <= MAX_DIFF else diff[:MAX_DIFF] + "\n[diff truncated: only check what's shown]\n"


def approval_gate():
    """Whether the staged changes may go on to the checks: those changing existing IDs only with the
    user's approval. Records the approval used, for the commit message's trailer."""
    used = Path(git("rev-parse", "--git-path", USED).strip())
    used.unlink(missing_ok=True)
    found = staged_changed_ids()
    if not found:
        return True
    if record := approval():
        print(f"Doc changes to existing IDs approved by {record['by']}: {record['reason']}", file=sys.stderr)
        used.write_text(str(approval_path()), encoding="utf-8")
        return True
    print(
        "These changes alter existing requirement or decision IDs, which needs the user's approval:\n  "
        + "\n  ".join(describe(found))
        + "\nAsk the user to review them and run `make approve-docs` in their terminal, then commit again."
        "\nApprovals are for the exact staged changes: any edit after approving needs approving again.",
        file=sys.stderr,
    )
    return False


def review_check():
    """The reviewer's prompt for changes to finished documents, unless they're approved already."""
    if approval():
        return None
    changed = [p for p in staged_docs() if finished(show("HEAD:" + p), p)]
    if not changed:
        return None
    before = "".join(f"\n===== {p} (before) =====\n{show('HEAD:' + p)}" for p in changed)
    diff = truncated(staged_diff())
    return REVIEW_TASK + documents(["CONTRIBUTING.md"]) + before + "\n===== the change =====\n" + diff


def commit_check():
    changed = git("diff", "--cached", "--name-only", "--diff-filter=AM").splitlines()
    docs = [p for p in changed if p in VISION or PHASE_DOC.fullmatch(p) or DECISION.fullmatch(p)]
    new = [p for p in docs if finished(show(":" + p), p) and not finished(show("HEAD:" + p), p)]
    if not new:
        return None
    include = list(new)
    for p in new:
        if m := DECISION.fullmatch(p):
            extra = VISION + citing(m.group(1))
        else:
            extra = [partner(p)] + (VISION if PHASE_DOC.fullmatch(p) else [])
        include += [q for q in extra if q not in include and finished(show(":" + q), q)]
    include += cited_decisions(include, decision_files())
    return COMMIT_TASK.format(new=", ".join(new)) + documents(["CONTRIBUTING.md"] + include)


def branch_name(text):
    """'mvp', from "mvp", "branch 'mvp'", "remote-tracking branch 'origin/mvp'" or "branch 'mvp' of <url>"."""
    match = re.search(r"branch '([^']+)'", text)
    name = match.group(1) if match else text.strip()
    for remote in git("remote").split():
        name = name.removeprefix(remote + "/")
    return name


def merge_source():
    for key, value in os.environ.items():  # set by git merge for pre-merge-commit
        if key.startswith("GITHEAD_"):
            return branch_name(value)
    msg = Path(git("rev-parse", "--git-path", "MERGE_MSG").strip())  # a merge committed after conflicts
    return branch_name(msg.read_text().splitlines()[0]) if msg.is_file() else None


def merge_check():
    target = git("symbolic-ref", "--short", "-q", "HEAD").strip()
    source = merge_source()
    if source and (source in ("main", target) or target.startswith(source + "-")):
        return None  # only bringing the branch up to date
    phase = (target if target != "main" else source or "").split("-")[0]
    paths = VISION + [f"docs/branches/{phase}_{kind}.md" for kind in ("requirements", "design")]
    paths = [p for p in paths if show(":" + p) is not None]
    if not paths:
        return None
    paths += cited_decisions(paths, decision_files())
    diff = git("diff", "--cached", "HEAD", "--", ".", ":(exclude)docs/des_req_templates")
    if not diff.strip():
        return None
    diff = truncated(diff)
    task = MERGE_TASK.format(source=source or "(unknown)", target=target or "(detached HEAD)")
    return task + documents(["CONTRIBUTING.md"] + paths) + "\n===== merge diff =====\n" + diff


def log(name, kind, prompt, answer, verdict):
    """Keep the prompt and answer in .git/doc-review/, for an evaluation set of the checks."""
    directory = Path(git("rev-parse", "--git-path", "doc-review").strip())
    directory.mkdir(exist_ok=True)
    now = datetime.now(UTC)
    record = dict(
        time=now.isoformat(timespec="seconds"),
        check=name,
        command=llm.command(kind),
        branch=git("symbolic-ref", "--short", "-q", "HEAD").strip(),
        verdict=verdict,
        prompt=prompt,
        answer=answer,
    )
    path = directory / f"{now:%Y%m%dT%H%M%S%f}-{name}.json"
    path.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")


def run(name, prompt, kind="check"):
    """Ask the model; whether it passed. name says what's checked: "commit", "review", "merge"."""
    what = {"review": "the changes to the SRS, SDD and decisions"}.get(name, f"the SRS and SDD ({name})")
    try:
        print(f"Checking {what} with `{' '.join(llm.command(kind))}`…", file=sys.stderr)
        answer = llm.ask(prompt, kind)
    except llm.Error as e:
        print(f"Doc check couldn't run: {e}\nTo skip it: --no-verify", file=sys.stderr)
        return False
    print(answer, file=sys.stderr)
    verdicts = re.findall(r"^\W*VERDICT:\s*(PASS|FAIL)\b", answer, re.MULTILINE)
    verdict = verdicts[-1] if verdicts else None
    log(name, kind, prompt, answer, verdict)
    if verdict == "PASS":
        return True
    reason = "found problems" if verdict else "gave no verdict"
    hint = " If the changes are what the user wants, they approve them: make approve-docs." if name == "review" else ""
    print(f"Doc check {reason}: fix them, or skip the check with --no-verify.{hint}", file=sys.stderr)
    return False


def add_trailer(message_file):
    """Add the approval the commit uses to its message, so git log shows every approved change."""
    used = Path(git("rev-parse", "--git-path", USED).strip())
    if not used.is_file():
        return
    record = json.loads(Path(used.read_text(encoding="utf-8")).read_text(encoding="utf-8"))
    reason = " ".join(record["reason"].split())
    git(
        "interpret-trailers",
        "--in-place",
        "--if-exists",
        "addIfDifferent",
        "--trailer",
        f"Docs-approved: {reason} ({record['by']})",
        message_file,
    )


def post_commit():
    """The approval is used up once its commit is made."""
    used = Path(git("rev-parse", "--git-path", USED).strip())
    if used.is_file():
        Path(used.read_text(encoding="utf-8")).unlink(missing_ok=True)
        used.unlink()


def main(mode, *args):
    if mode == "trailer":
        add_trailer(args[0])
        return 0
    if mode == "post-commit":
        post_commit()
        return 0
    if mode == "commit":
        if not approval_gate():
            return 1
        prompt = review_check()
        if prompt and not run("review", prompt, "review"):
            return 1
        prompt = commit_check()
        return 0 if prompt is None or run("commit", prompt) else 1
    if mode == "merge":
        prompt = merge_check()
        return 0 if prompt is None or run("merge", prompt) else 1
    sys.exit(__doc__.split("Usage: ")[1])


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]) if len(sys.argv) > 1 else main(""))
