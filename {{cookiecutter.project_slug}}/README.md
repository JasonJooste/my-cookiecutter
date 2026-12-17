# {{ cookiecutter.project_name }}

{{ cookiecutter.description }}

## Setup

```
make apt       # system packages (asks for sudo only if some are missing)
pipx install uv   # if uv isn't installed: it manages the Python packages
make mounts    # where each raw data directory lives on this machine
make           # download, mount, clean and index
make help      # what the pipeline builds, and the target for each output
```

Raw data kept outside the repo is mounted read-only in the hidden `.mounts/`, and each mount point under `raw/` is a symlink to it, so the mounts stay out of the file manager's sidebar. `make unmount` removes the symlinks too.

Settings are managed with [pydantic-settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/): the defaults are in `settings.yaml`, and `scripts/settings.py` declares each one's type. Override one for a run with `SETTINGS_<NAME>=<value> make <target>`.

Secrets are read from the system keyring: `make secret` stores one. It asks which secret (adding a new one to `settings.py`) and then its value, without showing it, so nothing goes on the command line or into your shell history. Where there's no keyring (SSH, cron, containers), put it in `~/.secrets/<name>` instead, with `chmod 600`.

{% if cookiecutter.ml %}
Training runs are logged with [MLflow](https://mlflow.org): parameters, metrics and the model, to `interim/mlflow/` by default (`make mlflow-ui` to browse them), or to a tracking server set in `settings.yaml`. See `scripts/tracking.py`.

{% endif %}
Data flows from `raw/` (yours) and `external/` (downloaded by `make external`) through `clean/` and `interim/` to the final outputs in `product/`.

`make lint` checks the code with ruff (`make format` fixes what it can) and `make test` runs the tests in `tests/`. Notebooks for exploring go in `notebooks/`; their outputs are stripped on commit.

`make clean` removes what's quick to rebuild; `make purge` removes all generated output, downloads included. See `CLAUDE.md` for the layout and conventions.
