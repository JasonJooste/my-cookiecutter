"""llm_keyring.py: llm gets the model's API key from the keyring, and falls back to its own lookup."""

import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "llm_keyring", Path(__file__).resolve().parents[1] / "scripts/git-hooks/llm_keyring.py"
)
llm_keyring = importlib.util.module_from_spec(spec)
spec.loader.exec_module(llm_keyring)


class FakeModel:
    needs_key = "anthropic"


@pytest.fixture
def ran(monkeypatch):
    calls = []
    monkeypatch.setattr(llm_keyring.cli, "main", lambda args, prog_name: calls.append(args))
    monkeypatch.setattr(llm_keyring.llm, "get_model", lambda name=None: FakeModel())
    return calls


def test_the_key_comes_from_the_keyring(monkeypatch, ran):
    store = {("llm", "anthropic"): "sk-test"}
    monkeypatch.setattr(llm_keyring.keyring, "get_password", lambda service, name: store.get((service, name)))
    llm_keyring.run(["--no-log", "-m", "some-model"])
    assert ran == [["prompt", "--key", "sk-test", "--no-log", "-m", "some-model"]]


def test_without_a_key_in_the_keyring_llm_looks_as_usual(monkeypatch, ran):
    monkeypatch.setattr(llm_keyring.keyring, "get_password", lambda service, name: None)
    llm_keyring.run(["--no-log"])
    assert ran == [["prompt", "--no-log"]]


def test_a_broken_keyring_is_no_key(monkeypatch, ran):
    def broken(service, name):
        raise llm_keyring.KeyringError("locked")

    monkeypatch.setattr(llm_keyring.keyring, "get_password", broken)
    llm_keyring.run(["--no-log"])
    assert ran == [["prompt", "--no-log"]]


def test_set_key_needs_a_terminal(monkeypatch):
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    with pytest.raises(SystemExit, match="terminal"):
        llm_keyring.set_key("anthropic")
