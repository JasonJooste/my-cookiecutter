"""Run llm with its API key from the system keyring, so the key isn't kept in plain text.

llm keeps keys in its own keys.json, in plain text, or reads them from environment variables. This
keeps them in the system keyring instead (GNOME Keyring, KWallet, macOS Keychain...): service "llm",
username the key's name in llm (anthropic, openai, gemini...: the model's needs_key). It runs with
.venv's Python, where llm and keyring are installed:

  run <llm arguments>   run llm in this process, passing the model's key from the keyring with --key.
                        In-process, so the key is in no command line. Without a key in the keyring
                        (or without a keyring, as over SSH), llm looks for one as it always does:
                        keys.json, then the provider's environment variable.
  set-key [NAME]        prompt for a key, unseen, and store it as NAME (the default model's key if
                        not given). This is what make llm-key runs.

llm.py runs this; nothing else needs to.
"""

import getpass
import sys
from pathlib import Path

# This directory holds llm.py, which would hide the llm package
HERE = Path(__file__).resolve().parent
sys.path = [p for p in sys.path if Path(p or ".").resolve() != HERE]
sys.modules.pop("llm", None)

import keyring  # noqa: E402
import llm  # noqa: E402
from keyring.errors import KeyringError  # noqa: E402
from llm.cli import cli  # noqa: E402

SERVICE = "llm"


def model_from(args):
    """The model llm will use for these arguments: -m/--model's, else the default."""
    for i, arg in enumerate(args):
        if arg in ("-m", "--model") and i + 1 < len(args):
            return llm.get_model(args[i + 1])
        if arg.startswith("--model="):
            return llm.get_model(arg.split("=", 1)[1])
    return llm.get_model()


def keyring_key(name):
    try:
        return keyring.get_password(SERVICE, name)
    except KeyringError:
        return None


def run(args):
    try:
        model = model_from(args)
    except llm.UnknownModelError as e:
        sys.exit(f"{e}. llm models lists them; a provider's plugin may be missing.")
    name = getattr(model, "needs_key", None)
    if name and "--key" not in args and (key := keyring_key(name)):
        args = ["--key", key, *args]
    cli.main(args=["prompt", *args], prog_name="llm")


def set_key(name=None):
    if not sys.stdin.isatty():
        sys.exit("make llm-key needs a terminal, to type the key into.")
    if not name:
        default = getattr(llm.get_model(), "needs_key", None) or ""
        name = input(f"Key name in llm (anthropic, openai, gemini...) [{default}]: ").strip() or default
        if not name:
            sys.exit("No key name given.")
    value = getpass.getpass(f"The {name} API key (not shown): ").strip()
    if not value:
        sys.exit("No key given: nothing stored.")
    try:
        keyring.set_password(SERVICE, name, value)
    except KeyringError as e:
        sys.exit(f"The keyring couldn't store it ({e}). Without one, use llm keys set {name}.")
    print(f'Stored in the keyring (service "{SERVICE}", username "{name}").')


if __name__ == "__main__":
    match sys.argv[1:2]:
        case ["run"]:
            run(sys.argv[2:])
        case ["set-key"]:
            set_key(*sys.argv[2:3])
        case _:
            sys.exit(__doc__)
