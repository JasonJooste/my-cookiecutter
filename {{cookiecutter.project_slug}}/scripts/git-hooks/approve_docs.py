#!/usr/bin/env python3
"""Approve the staged changes to the requirements, design and decision documents: the user's step,
never an agent's (make approve-docs).

The commit check stops a commit that changes or removes an existing ID in a finished document, and
the reviewer stops other changes that weaken one. This shows the staged changes to docs/, with the
IDs they touch first, asks for a one-line reason, and records the approval in .git/doc-approvals/,
named by the hash of exactly those changes: commit them as they are, and the check lets them
through and adds "Docs-approved: <reason>" to the commit message. Any edit after approving changes
the hash, so it needs approving again. It needs a terminal: an agent's commands don't have one.

Usage: make approve-docs   (or python3 scripts/git-hooks/approve_docs.py)
"""

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from doc_changes import approval, approve, describe, staged_changed_ids, staged_diff  # noqa: E402


def main():
    if len(sys.argv) > 1:
        sys.exit(__doc__.split("Usage: ")[1].strip())
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        sys.exit("approve-docs is the user's step, and needs a terminal: run `make approve-docs` in yours.")
    diff = staged_diff(color=True)
    if not diff.strip():
        sys.exit("No staged changes to docs/ to approve: stage them first (git add).")
    if record := approval():
        print(f"These exact changes are approved already, by {record['by']}: {record['reason']}")
        return
    found = staged_changed_ids()
    # Shown through a pager, as the diff can be long
    subprocess.run(["less", "-R", "-F", "-X"] if sys.platform != "win32" else ["more"], input=diff, text=True)
    print()
    if found:
        print("Existing IDs these changes alter:\n  " + "\n  ".join(describe(found)))
    else:
        print("These changes alter no existing ID's definition (the reviewer may still have stopped them).")
    print("\nApprove them? Only if you've read them: they'll be committed as they are.")
    try:
        reason = input("Reason, one line, for the commit message (empty to cancel): ").strip()
    except (EOFError, KeyboardInterrupt):
        reason = ""
    if not reason:
        sys.exit("\nNot approved.")
    path = approve(reason, found)
    print(f"Approved ({path.name}). Commit the staged changes as they are.")


if __name__ == "__main__":
    main()
