"""Send a prompt to an LLM and return its answer: the one place the doc checks call a model.

By default the model is called through simonw's llm (https://llm.datasette.io), installed into .venv
by make venv: one command for OpenAI, Anthropic, Gemini, local models through Ollama and more,
each through a plugin, so the checks don't depend on any one provider. To set it up:
  uv add --dev llm-anthropic               the provider's plugin, once per project (OpenAI needs none;
                                           llm-gemini, llm-ollama... for others), then make venv
  .venv/bin/llm keys set anthropic         its API key, once per machine. llm keeps it in its own
                                           keys.json (llm keys path), outside the repo; or set the
                                           provider's environment variable, e.g. ANTHROPIC_API_KEY
  .venv/bin/llm models default <model>     the model used when none is set below (llm models lists them)

Each kind of check can use its own model, set per clone with git config (empty: llm's default):
  git config docs.checkModel <model>     the consistency checks of the documents (check_docs.py)
  git config docs.reviewModel <model>    the reviewer of changes to the documents. Using a different
                                         model, or provider, from the coding agent's gives a second
                                         opinion that doesn't share its blind spots.

To use another command altogether, one that reads the prompt on stdin and prints the answer, set
git config llm.command "<command>" (or $LLM_COMMAND), e.g. "claude -p" or "ollama run llama3.1".
It's used for every check as it is, without the models above.

Usage: python3 scripts/git-hooks/llm.py [check|review] < prompt.txt
"""

import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
VENV_LLM = BASE_DIR / ".venv/bin/llm"
MODEL_KEYS = {"check": "docs.checkModel", "review": "docs.reviewModel"}


class Error(Exception):
    pass


def git_config(key):
    return subprocess.run(["git", "config", "--get", key], capture_output=True, text=True).stdout.strip()


def command(kind="check"):
    """The command to run for a kind of check: llm.command if set, else llm with that kind's model."""
    configured = os.environ.get("LLM_COMMAND") or git_config("llm.command")
    if configured:
        return shlex.split(configured)
    llm = str(VENV_LLM) if VENV_LLM.exists() else shutil.which("llm") or "llm"
    # --no-log: llm would otherwise keep every prompt, documents and diffs included, in its own database
    cmd = [llm, "--no-log"]
    if model := git_config(MODEL_KEYS[kind]):
        cmd += ["-m", model]
    return cmd


def ask(prompt, kind="check"):
    cmd = command(kind)
    # Git sets GIT_INDEX_FILE and friends for hooks; the model's command shouldn't inherit them.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    try:
        result = subprocess.run(cmd, input=prompt, capture_output=True, text=True, env=env)
    except FileNotFoundError:
        raise Error(f"{cmd[0]} not found: run make venv, or set llm.command (see {__file__})") from None
    if result.returncode:
        raise Error(f"{shlex.join(cmd)} failed ({result.returncode}): {result.stderr.strip()[-500:]}")
    return result.stdout


if __name__ == "__main__":
    try:
        print(ask(sys.stdin.read(), *sys.argv[1:2]))
    except Error as e:
        sys.exit(str(e))
