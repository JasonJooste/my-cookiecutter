# {{ cookiecutter.project_name }}

{{ cookiecutter.description }}

## Setup

```
make apt       # system packages (asks for sudo only if some are missing)
pipx install uv   # if uv isn't installed: it manages the Python packages
{% if cookiecutter.kind == "data" %}
make mounts    # where each raw data directory lives on this machine
make           # download, mount, clean and index
make help      # what the pipeline builds, and the target for each output
{% else %}
make           # install into .venv, lint and test
make help      # the targets
{% endif %}
```

{% if cookiecutter.kind == "data" %}
Raw data kept outside the repo is mounted read-only in the hidden `.mounts/`, and each mount point under `data/raw/` is a symlink to it, so the mounts stay out of the file manager's sidebar. `make unmount` removes the symlinks too.

Settings are managed with [pydantic-settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/): the defaults are in `settings.yaml`, and `scripts/settings.py` declares each one's type. Override one for a run with `SETTINGS_<NAME>=<value> make <target>`.
{% else %}
The package is in `src/{{ cookiecutter.project_slug }}/`, installed into `.venv` in editable mode, so the tests and `uv run` use the working copy.

Settings are managed with [pydantic-settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/): the defaults are in `settings.yaml`, and `src/{{ cookiecutter.project_slug }}/settings.py` declares each one's type. Override one for a run with `SETTINGS_<NAME>=<value>`.
{% endif %}

Secrets are read from the system keyring: `make secret` stores one. It asks which secret (adding a new one to `settings.py`) and then its value, without showing it, so nothing goes on the command line or into your shell history. Where there's no keyring (SSH, cron, containers), put it in `~/.secrets/<name>` instead, with `chmod 600`.

{% if cookiecutter.ml %}
Training runs are logged with [MLflow](https://mlflow.org): parameters, metrics and the model, to `data/interim/mlflow/` by default (`make mlflow-ui` to browse them), or to a tracking server set in `settings.yaml`. See `scripts/tracking.py`.

{% endif %}
{% if cookiecutter.kind == "data" %}
Data flows from `data/raw/` (yours) and `data/external/` (downloaded by `make external`) through `data/interim/clean/` and `data/interim/` to the final outputs in `data/product/`.

`make lint` checks the code with ruff (`make format` fixes what it can) and `make test` runs the tests in `tests/`. Notebooks for exploring go in `notebooks/`; their outputs are stripped on commit.

`make clean` removes what's quick to rebuild; `make purge` removes all generated output, downloads included. See `AGENTS.md` for the layout and conventions.
{% else %}
`make lint` checks the code with ruff (`make format` fixes what it can) and `make test` runs the tests in `tests/`. `make clean` removes caches and build output. See `AGENTS.md` for the layout and conventions.
{% endif %}
