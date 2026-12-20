"""The project's settings, managed with pydantic-settings.

    from settings import settings
    settings.example_threshold
    settings.example_api_key.get_secret_value()     a secret (None if it isn't set)

Every setting is a typed field on Settings below, and its default value is in settings.yaml
at the repo root: that file is the one place to see and change the defaults. A key in
settings.yaml that isn't a field here is an error, as is a value of the wrong type.

Where each value comes from, highest first:
  1. an environment variable SETTINGS_<FIELD>, e.g. SETTINGS_EXAMPLE_THRESHOLD=0.9 make index
     (nested fields join with __: SETTINGS_SECTION__FIELD), for a one-off run
  2. secrets only: the system keyring (GNOME Keyring, KWallet...), service "secrets", the
     field name as the username. Set one with `make secret`, which prompts for it.
  3. secrets only: the file ~/.secrets/<field>, for when there's no keyring (SSH, cron,
     containers). Keep it chmod 600.
  4. settings.yaml, the defaults

To add a setting, add the field here and its default to settings.yaml, with a comment there
saying what it's for. Don't give fields defaults here: settings.yaml holds them all.
Secrets are the exception: a secret is a `SecretStr | None = None` field and never goes in
settings.yaml. Not every target needs every secret, so a missing one is None rather than an
error: check for it where it's used. make secret adds a new one's field for you.

Run as a script, it stores a secret (what make secret runs):
  store-secret    ask which secret (one in Settings, or a new one, whose field it adds here),
                  prompt for its value, unseen, and put it in the keyring
"""

import getpass
import keyword
import re
import sys
import types
import typing
from pathlib import Path

import keyring
from keyring.errors import KeyringError
from pydantic import BaseModel, ConfigDict, SecretStr
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict, YamlConfigSettingsSource

from repo import BASE_DIR

SETTINGS_YAML = BASE_DIR / "settings.yaml"
SETTINGS_PY = Path(__file__).resolve()
SECRETS = Path.home() / ".secrets"
KEYRING_SERVICE = "secrets"


def is_secret(annotation):
    """Whether a field's type is SecretStr, or SecretStr | None."""
    if annotation is SecretStr:
        return True
    if typing.get_origin(annotation) in (typing.Union, types.UnionType):
        return SecretStr in typing.get_args(annotation)
    return False


def read_secret(name):
    """A secret from the keyring, else from ~/.secrets/<name>, else None.
    No keyring, or a locked one, falls through to the file."""
    try:
        value = keyring.get_password(KEYRING_SERVICE, name)
    except KeyringError:
        value = None
    if value is None and (SECRETS / name).is_file():
        value = (SECRETS / name).read_text(encoding="utf-8").strip()
    return value


class SecretsSource(PydanticBaseSettingsSource):
    """Secret fields, from read_secret()."""

    def get_field_value(self, field, field_name):
        value = read_secret(field_name) if is_secret(field.annotation) else None
        return value, field_name, False

    def __call__(self):
        values = {}
        for name, field in self.settings_cls.model_fields.items():
            value, _, _ = self.get_field_value(field, name)
            if value is not None:
                values[name] = value
        return values


class Section(BaseModel):
    """A group of settings: a mapping in settings.yaml. Unknown keys are errors here too."""

    model_config = ConfigDict(extra="forbid")


class DocChecks(Section):
    """The LLM checks of the documents, used by scripts/git-hooks/llm.py. What each one does is in
    settings.yaml."""

    check_model: str | None
    review_model: str | None
    llm_command: str | None


# ml:start (removed by the template when the project doesn't train models)
class Mlflow(Section):
    """Model tracking, used by scripts/tracking.py. What each one does is in settings.yaml."""

    tracking_uri: str | None
    username: str | None
    experiment: str
    autolog: bool
    log_models: bool
    log_input_examples: bool
    log_datasets: bool
    ui_port: int
    # ml:end


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        yaml_file=SETTINGS_YAML,
        env_prefix="SETTINGS_",
        env_nested_delimiter="__",
        extra="forbid",
    )

    example_threshold: float
    doc_checks: DocChecks

    # ml:start
    mlflow: Mlflow
    # ml:end

    # Example secret: replace with the project's own (no entry in settings.yaml)
    example_api_key: SecretStr | None = None
    # ml:start
    # For an MLflow tracking server (settings.yaml: mlflow.tracking_uri)
    mlflow_tracking_password: SecretStr | None = None
    mlflow_tracking_token: SecretStr | None = None
    # ml:end
    # make secret adds new secrets above this line

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return (
            init_settings,
            env_settings,
            SecretsSource(settings_cls),
            YamlConfigSettingsSource(settings_cls),
        )


settings = Settings()


# Above this line in Settings, make secret adds the fields of new secrets
SECRETS_END = "    # make secret adds new secrets above this line\n"


def secret_fields():
    return sorted(n for n, f in Settings.model_fields.items() if is_secret(f.annotation))


def add_secret_field(name, comment, path=None):
    """Add `name: SecretStr | None = None` to Settings, with comment above it."""
    path = path or SETTINGS_PY
    text = path.read_text(encoding="utf-8")
    if text.count(SECRETS_END) != 1:
        sys.exit(f"Can't find where to add the field in {path.name}: {SECRETS_END.strip()!r} has gone.")
    field = f"    # {comment}\n    {name}: SecretStr | None = None\n"
    tmp = path.with_name(f".tmp.{path.name}")
    tmp.write_text(text.replace(SECRETS_END, field + SECRETS_END), encoding="utf-8")
    tmp.replace(path)


def ask(prompt, hidden=False):
    """A line typed at the terminal; empty on Ctrl-D or Ctrl-C."""
    try:
        return (getpass.getpass(prompt) if hidden else input(prompt)).strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return ""


def store_secret():
    """Ask which secret to store, and its value, and put it in the keyring. A new secret's field is
    added to Settings, once the value is stored. Nothing goes on a command line, so nothing reaches
    shell history."""
    fields = secret_fields()
    print(f"Secrets in settings.py: {', '.join(fields) or 'none yet'}")
    name = ask("Which secret? (one of those, or a new snake_case name): ")
    if not name:
        sys.exit("Nothing stored.")
    new = name not in fields
    if new:
        if name in Settings.model_fields:
            sys.exit(f"{name} is a setting, not a secret: its value goes in settings.yaml. Nothing stored.")
        if not re.fullmatch(r"[a-z][a-z0-9_]*", name) or keyword.iskeyword(name) or name.startswith("model_"):
            sys.exit(
                "A secret's name is snake_case (lowercase letters, digits and _, not starting model_)"
                " so it can be a field in settings.py. Nothing stored."
            )
        comment = ask(f"{name} is new: what is it for? (a line in settings.py; empty to cancel): ")
        if not comment:
            sys.exit("Nothing stored.")
    value = ask(f"Value for {name} (not shown): ", hidden=True)
    if not value:
        sys.exit("Nothing typed, so nothing was stored.")
    keyring.set_password(KEYRING_SERVICE, name, value)
    print(f"Stored {name} in the keyring.")
    if new:
        add_secret_field(name, comment)
        print(f"Added {name} to Settings in {SETTINGS_PY.name}: read it as settings.{name}.")


if __name__ == "__main__":
    if sys.argv[1:] != ["store-secret"]:
        sys.exit("Usage: make secret")
    store_secret()
