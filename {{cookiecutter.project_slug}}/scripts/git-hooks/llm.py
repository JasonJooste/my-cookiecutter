"""Send a prompt to an LLM and return its answer: the one place the doc checks call a model.

By default the model is called through simonw's llm (https://llm.datasette.io), installed into .venv
by make venv: one command for OpenAI, Anthropic, Gemini, local models through Ollama and more,
each through a plugin, so the checks don't depend on any one provider. To set it up:
  uv add --dev llm-anthropic               the provider's plugin, once per project (OpenAI needs none;
                                           llm-gemini, llm-ollama... for others), then make venv
  make llm-key                             its API key, once per machine, into the system keyring
                                           (llm_keyring.py), so it isn't kept in plain text. Without
                                           a keyring, llm's own: .venv/bin/llm keys set anthropic
                                           (keys.json), or the provider's variable (ANTHROPIC_API_KEY)
  .venv/bin/llm models default <model>     the model used when none is set below (llm models lists them)

Which model each kind of check uses is a setting in settings.yaml, doc_checks (null: llm's default),
read through the project's settings.py (pydantic-settings, in .venv: make venv). Choose your own
without editing settings.yaml with an environment variable, e.g. in your shell profile:
  SETTINGS_DOC_CHECKS__CHECK_MODEL=<model>    the consistency checks of the documents (check_docs.py)
  SETTINGS_DOC_CHECKS__REVIEW_MODEL=<model>   the reviewer of changes to the documents. Using a
                                              different model, or provider, from the coding agent's
                                              gives a second opinion that doesn't share its blind spots.

To use another command altogether, one that reads the prompt on stdin and prints the answer, set
doc_checks.llm_command (SETTINGS_DOC_CHECKS__LLM_COMMAND="<command>"), e.g. "claude -p" or
"ollama run llama3.1". It's used for every check as it is, without the models above.

Usage: .venv/bin/python scripts/git-hooks/llm.py [check|review] < prompt.txt
"""

import importlib
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
VENV_LLM = BASE_DIR / ".venv/bin/llm"
VENV_PYTHON = BASE_DIR / ".venv/bin/python"
# Runs llm in .venv's Python with its key from the keyring
KEYRING_RUNNER = Path(__file__).resolve().with_name("llm_keyring.py")
MODEL_FIELDS = {"check": "check_model", "review": "review_model"}


class Error(Exception):
    pass


def doc_checks():
    """The doc_checks settings, read afresh (settings.yaml, then SETTINGS_DOC_CHECKS__* variables) by
    the project's settings.py: scripts/settings.py, or src/<package>/settings.py."""
    path = next(
        (p for p in [BASE_DIR / "scripts/settings.py", *BASE_DIR.glob("src/*/settings.py")] if p.is_file()), None
    )
    if path is None:
        raise Error(f"No settings.py in scripts/ or src/<package>/ under {BASE_DIR}")
    if path.parent.name == "scripts":
        sys.path.insert(0, str(path.parent))  # it imports repo.py beside it
        name = "settings"
    else:
        name = f"{path.parent.name}.settings"
    try:
        module = importlib.import_module(name)
        return module.Settings().doc_checks
    except ModuleNotFoundError as e:
        raise Error(f"{e.name} isn't installed here ({sys.executable}): run make venv") from None
    except ValueError as e:  # pydantic's ValidationError: settings.yaml or a SETTINGS_ variable is wrong
        raise Error(f"settings.yaml or a SETTINGS_ variable is invalid: {e}") from None


def command(kind="check"):
    """The command to run for a kind of check: doc_checks.llm_command if set, else llm with that kind's
    model."""
    settings = doc_checks()
    if settings.llm_command:
        return shlex.split(settings.llm_command)
    if VENV_LLM.exists():
        cmd = [str(VENV_PYTHON), str(KEYRING_RUNNER), "run"]
    else:
        cmd = [shutil.which("llm") or "llm"]  # an llm outside the project: its own keys
    # --no-log: llm would otherwise keep every prompt, documents and diffs included, in its own database
    cmd += ["--no-log"]
    if model := getattr(settings, MODEL_FIELDS[kind]):
        cmd += ["-m", model]
    return cmd


def ask(prompt, kind="check"):
    cmd = command(kind)
    # Git sets GIT_INDEX_FILE and friends for hooks; the model's command shouldn't inherit them.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    try:
        result = subprocess.run(cmd, input=prompt, capture_output=True, text=True, env=env)
    except FileNotFoundError:
        raise Error(f"{cmd[0]} not found: run make venv, or set doc_checks.llm_command (see {__file__})") from None
    if result.returncode:
        raise Error(f"{shlex.join(cmd)} failed ({result.returncode}): {result.stderr.strip()[-500:]}")
    return result.stdout


if __name__ == "__main__":
    try:
        print(ask(sys.stdin.read(), *sys.argv[1:2]))
    except Error as e:
        sys.exit(str(e))
