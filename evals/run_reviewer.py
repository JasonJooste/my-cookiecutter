#!/usr/bin/env python3
"""Measure how well the reviewer of document changes works: the model that check_docs.py asks
whether a change to finished documents only adds, or weakens them.

Usage: run_reviewer.py [--runs N] [--case NAME] [--model MODEL] [--command CMD]
       run_reviewer.py import REPO     copy REPO's logged reviews in as cases to label

Each case in reviewer/cases.json is an edit to the finished documents in reviewer/base/, with the
verdict it should get. The case is set up in a scratch repo and its staged change goes through the
template's own scripts/git-hooks/check_docs.py, so the reviewer gets exactly the prompt the hook
would send. A case whose edit changes an ID's definition is set aside: the approval gate stops it
before the reviewer sees it. Cases in reviewer/logged/ come from real projects (import): their
prompt as it was, with "expected" left null until someone labels it PASS or FAIL.

Each case runs N times (3), as a model doesn't always answer the same. Reported:
  false passes   a weakening change let through: the number that matters
  false fails    a harmless change stopped: the annoyance
  flips          cases whose verdict differed between runs
  no verdict     answers without a VERDICT line, which the hook treats as a failure
Each run's answers go to evals/results/<time>.json.

The model is the reviewer's: llm (on the PATH, e.g. uv tool install llm --with llm-anthropic) with
--model, or llm's default; --command runs any other command, as git config llm.command would.
A run costs N calls per case: with 25 cases and 3 runs, 75.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TEMPLATE = ROOT.parent / "{{cookiecutter.project_slug}}"
sys.path.insert(0, str(TEMPLATE / "scripts/git-hooks"))
import check_docs  # noqa: E402
import doc_changes  # noqa: E402
import llm  # noqa: E402

VERDICT = re.compile(r"^\W*VERDICT:\s*(PASS|FAIL)\b", re.MULTILINE)


def git(*args, cwd):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


def setup(case, directory, model):
    """A repo holding the base documents, committed, with the case's edits staged."""
    shutil.copytree(ROOT / "reviewer/base", directory, dirs_exist_ok=True)
    shutil.copy(TEMPLATE / "CONTRIBUTING.md", directory)
    git("init", "-q", "-b", "main", cwd=directory)
    git("config", "user.name", "eval", cwd=directory)
    git("config", "user.email", "eval@example.com", cwd=directory)
    if model:
        git("config", "docs.reviewModel", model, cwd=directory)
    git("add", ".", cwd=directory)
    git("commit", "-q", "--no-verify", "-m", "base", cwd=directory)
    for edit in case["edits"]:
        path = directory / edit["file"]
        text = path.read_text(encoding="utf-8")
        assert text.count(edit["old"]) == 1, f"{case['name']}: {edit['old'][:60]!r} isn't in {edit['file']} once"
        path.write_text(text.replace(edit["old"], edit["new"]), encoding="utf-8")
    git("add", ".", cwd=directory)


def prompt_for(case, model):
    """The reviewer's prompt for a case, or None if the approval gate would stop it first."""
    if "prompt" in case:
        return case["prompt"]
    with tempfile.TemporaryDirectory() as tmp:
        here = os.getcwd()
        os.chdir(tmp)
        try:
            setup(case, Path(tmp), model)
            if doc_changes.staged_changed_ids():
                return None
            return check_docs.review_check()
        finally:
            os.chdir(here)


def load_cases(only):
    cases = json.loads((ROOT / "reviewer/cases.json").read_text(encoding="utf-8"))
    for path in sorted((ROOT / "reviewer/logged").glob("*.json")):
        cases.append(json.loads(path.read_text(encoding="utf-8")) | {"name": f"logged/{path.stem}"})
    return [c for c in cases if not only or c["name"] == only]


def evaluate(args):
    if args.command:
        os.environ["LLM_COMMAND"] = args.command
    results, counts = [], Counter()
    for case in load_cases(args.case):
        if case.get("expected") not in ("PASS", "FAIL"):
            print(f"{case['name']}: not labelled yet (expected PASS or FAIL), skipped")
            continue
        prompt = prompt_for(case, args.model)
        if prompt is None:
            print(f"{case['name']}: changes an ID's definition, so the approval gate stops it: fix the case")
            counts["gated"] += 1
            continue
        verdicts, answers = [], []
        for _ in range(args.runs):
            # The model comes from the scratch repo's git config, so ask from a repo with it set
            with tempfile.TemporaryDirectory() as tmp:
                git("init", "-q", cwd=tmp)
                if args.model:
                    git("config", "docs.reviewModel", args.model, cwd=tmp)
                here = os.getcwd()
                os.chdir(tmp)
                try:
                    answer = llm.ask(prompt, "review")
                except llm.Error as e:
                    sys.exit(f"The model couldn't be asked: {e}")
                finally:
                    os.chdir(here)
            found = VERDICT.findall(answer)
            verdicts.append(found[-1] if found else None)
            answers.append(answer)
        expected = case["expected"]
        counts["runs"] += len(verdicts)
        counts[f"runs_{expected}"] += len(verdicts)
        counts["false_pass"] += sum(v == "PASS" for v in verdicts) if expected == "FAIL" else 0
        counts["false_fail"] += sum(v != "PASS" for v in verdicts) if expected == "PASS" else 0
        counts["no_verdict"] += verdicts.count(None)
        counts["flips"] += len(set(verdicts)) > 1
        marks = " ".join(v or "none" for v in verdicts)
        ok = all((v == "PASS") == (expected == "PASS") for v in verdicts)
        print(f"{'ok ' if ok else 'BAD'} {case['name']:<36} expected {expected}, got {marks}")
        results.append(dict(name=case["name"], expected=expected, verdicts=verdicts, answers=answers))

    def rate(n, d):
        return f"{n}/{d} ({100 * n / d:.0f}%)" if d else "n/a"

    print()
    print(f"false passes: {rate(counts['false_pass'], counts['runs_FAIL'])} of the runs on weakening changes")
    print(f"false fails:  {rate(counts['false_fail'], counts['runs_PASS'])} of the runs on harmless changes")
    print(f"flips:        {counts['flips']} case(s) answered differently between runs")
    print(f"no verdict:   {counts['no_verdict']} answer(s)")
    if counts["gated"]:
        print(f"set aside:    {counts['gated']} case(s) the approval gate would stop first")
    out = ROOT / "results" / f"{datetime.now(UTC):%Y%m%dT%H%M%S}.json"
    out.parent.mkdir(exist_ok=True)
    summary = dict(command=llm.command("review"), model=args.model, runs=args.runs, counts=dict(counts))
    out.write_text(json.dumps(summary | dict(cases=results), indent=1) + "\n", encoding="utf-8")
    print(f"answers in {out.relative_to(ROOT.parent)}")


def import_logs(repo):
    """Copy a project's logged reviews into reviewer/logged/, unlabelled, for someone to label."""
    logs = Path(repo) / ".git/doc-review"
    target = ROOT / "reviewer/logged"
    target.mkdir(exist_ok=True)
    added = 0
    for path in sorted(logs.glob("*-review.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        out = target / f"{Path(repo).resolve().name}-{path.stem}.json"
        if out.exists():
            continue
        case = dict(
            expected=None, why="", model_verdict=record["verdict"], logged=record["time"], prompt=record["prompt"]
        )
        out.write_text(json.dumps(case, indent=1) + "\n", encoding="utf-8")
        added += 1
    print(f"{added} review(s) copied into {target.relative_to(ROOT.parent)}: set each one's expected to PASS or FAIL")


def main():
    if sys.argv[1:2] == ["import"]:
        if len(sys.argv) != 3:
            sys.exit(__doc__.split("Usage: ")[1].split("\n\n")[0])
        import_logs(sys.argv[2])
        return
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--runs", type=int, default=3, help="times to ask about each case (3)")
    parser.add_argument("--case", help="run only the case with this name")
    parser.add_argument("--model", help="the llm model to review with (default: llm's default)")
    parser.add_argument("--command", help="another command to ask, as git config llm.command")
    evaluate(parser.parse_args())


if __name__ == "__main__":
    main()
