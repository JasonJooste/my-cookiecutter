"""Tests of settings.py: the example setting (delete those once it's gone), and storing secrets."""

import pytest

{% if cookiecutter.kind == "data" %}
import settings as module
{% else %}
from {{ cookiecutter.project_slug }} import settings as module
{% endif %}


def test_default_comes_from_settings_yaml():
    assert isinstance(module.Settings().example_threshold, float)


def test_environment_overrides_a_setting(monkeypatch):
    monkeypatch.setenv("SETTINGS_EXAMPLE_THRESHOLD", "0.9")
    assert module.Settings().example_threshold == 0.9


# A new secret's name: one no project will have
@pytest.fixture
def secret(monkeypatch, tmp_path):
    """make secret, answering its questions from a list, with the keyring a dict and settings.py a
    copy in tmp_path. Returns (answer, keyring, copy, original): answer(*replies) runs it."""
    stored = {}
    copy = tmp_path / "settings.py"
    original = module.SETTINGS_PY.read_text()
    copy.write_text(original)
    monkeypatch.setattr(module, "SETTINGS_PY", copy)
    monkeypatch.setattr(module.keyring, "set_password", lambda service, name, value: stored.update({name: value}))

    def answer(*replies):
        replies = iter(replies)
        monkeypatch.setattr("builtins.input", lambda prompt: next(replies))
        monkeypatch.setattr(module.getpass, "getpass", lambda prompt: next(replies))
        module.store_secret()

    return answer, stored, copy, original


def test_stores_an_existing_secret(secret):
    answer, keyring, copy, original = secret
    answer("example_api_key", "s3cret")
    assert keyring == {"example_api_key": "s3cret"}
    assert copy.read_text() == original


def test_adds_a_new_secret_to_settings(secret):
    answer, keyring, copy, original = secret
    answer("secret_added_by_test", "pushes the release", "s3cret")
    assert keyring == {"secret_added_by_test": "s3cret"}
    text = copy.read_text()
    assert "    # pushes the release\n    secret_added_by_test: SecretStr | None = None\n" + module.SECRETS_END in text
    compile(text, "settings.py", "exec")


@pytest.mark.parametrize("name", ["example_threshold", "Not-A-Name", "class", "model_x"])
def test_refuses_a_name_that_cant_be_a_secret(secret, name):
    answer, keyring, copy, original = secret
    with pytest.raises(SystemExit):
        answer(name, "a comment", "s3cret")
    assert keyring == {}
    assert copy.read_text() == original


@pytest.mark.parametrize("replies", [("",), ("secret_added_by_test", ""), ("secret_added_by_test", "a comment", "")])
def test_an_empty_answer_stores_nothing(secret, replies):
    answer, keyring, copy, original = secret
    with pytest.raises(SystemExit):
        answer(*replies)
    assert keyring == {}
    assert "secret_added_by_test" not in copy.read_text()
