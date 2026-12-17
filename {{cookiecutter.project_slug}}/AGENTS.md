# {{ cookiecutter.project_name }}

{{ cookiecutter.description }}

This file is for coding agents working on the project, whichever agent that is. What agents may not do here, and which of those each agent's config enforces, is in `docs/agent-setup.md`.

## Layout
{% if cookiecutter.kind == "data" %}
- `data/`: all the data.
  - `data/raw/`: source data, only ever read. Small files are tracked in git; the rest are bind-mounted read-only from outside the repo (`scripts/mounts.py`): each mount point is a symlink to the mount in `.mounts/`. Never write, move or delete anything in it.
  - `data/external/`: third-party data, downloaded by `make external`, one directory per source in `scripts/download/`. Never edited by hand: a fix is a cleaner, as for `data/raw/`. Each source is downloaded once; deleting its directory downloads it again. `make clean` spares it.
  - `data/interim/`: the intermediate outputs between the sources and `data/product/`, one directory per step. `clean/` is the first, and `index/` describes everything in `clean/`.
    - `clean/`: built by `make clean-data`, never edited by hand. It mirrors `data/raw/`, and `data/external/` as `clean/external/`: a file claimed by a cleaner in `scripts/clean/` is rewritten, everything else is a symlink back to its source. `clean/.sources.csv` maps each file to its source.
  - `data/product/`: the final outputs, what the project exists to make, one directory per output.
- `scripts/`: one script per step, each run by a make target. Docstring first, with a `Usage:` line.
- `scripts/download/`, `scripts/clean/`, `scripts/index/`: download sources, cleaners and indexers, picked up by file name (see the docstrings of `build_external.py`, `build_clean.py` and `build_index.py`; `_example*.py` show the shape).
- `tests/`: pytest tests (`make test`). `scripts/` is on the path, and the `load` fixture in `conftest.py` loads a plugin by its path.
- `notebooks/`: for exploring, named `<number>-<initials>-<description>.ipynb` (e.g. `1.0-jqp-photo-dates.ipynb`), run in `.venv`'s kernel. Their outputs are stripped on commit (nbstripout, set up by `make hooks`).
- `settings.yaml`: the default settings, read by `scripts/settings.py` (see Conventions).
{% else %}
- `src/{{ cookiecutter.project_slug }}/`: the package, installed into `.venv` in editable mode by `make venv`. Each module has a docstring saying what it's for.
- `tests/`: pytest tests (`make test`), importing the package as `{{ cookiecutter.project_slug }}`.
- `settings.yaml`: the default settings, read by `src/{{ cookiecutter.project_slug }}/settings.py` (see Conventions).
- `scripts/git-hooks/`: the document checks (see below).
{% endif %}
- `AGENTS.md` (this file): the conventions for coding agents; `docs/agent-setup.md`: what they may not do, and where that's enforced.
- `docs/`: the vision SRS and SDD (`vision_requirements.md`, `vision_design.md`), one requirements and design pair per phase in `docs/branches/` (`<phase>_requirements.md`, `<phase>_design.md`), one MADR record per design decision in `docs/decisions/` (`D-nnn-<title>.md`, see its README), the vendored templates in `docs/des_req_templates/`, and how to use the files the user edits by hand: input formats, review tools.

## Requirements, design and branches
`CONTRIBUTING.md` is the standard workflow, shared by every project made from the template: follow it. In short: branches are `main` → `<phase>` → `<phase>-<feature>`, and plans nest two levels: the vision on `main`, and one requirements and design pair per phase, written before the code, that cites the vision by ID, only adds detail, and also tracks the phase's progress (status line), what was decided and against what (decision records in `docs/decisions/`, listed in the design documents' §4) and how it's verified (SRS §4). Feature branches are implementation only: no documents of their own, but what they settle goes into the phase documents in the same branch. The vision, the phase documents and the code never contradict each other (fix one before merging); requirement and decision IDs are never reused. Don't edit the standard sections of `CONTRIBUTING.md`; project-specific rules go in its last section. Git hooks have an LLM check the documents on commit and merge (`scripts/git-hooks/`): when one fails, fix what it reports, and never skip the check (`--no-verify`, `-n`) or change the hooks setup; whether to skip is the user's call. Once a document is finished, changing or removing an existing requirement or decision ID needs the user's approval, and so does any change the reviewer says weakens it. When the check stops a commit for that, stop and ask the user: show them what changed and why, and let them run `make approve-docs` themselves. Never run it, never write to `.git/doc-approvals/`, and never reword a change so it slips past the check: only adding detail goes through without approval.

## Conventions
{% if cookiecutter.kind == "data" %}
- The Makefile is the entry point. Every output has a target, and the header comment lists each output, what it's made from and its target: keep it current.
- Read from `data/interim/clean/`, never from `data/raw/` or `data/external/` directly; only cleaners read them. Paths come from `scripts/repo.py` (`CLEAN`, `INTERIM`, `PRODUCT`...).
- A fix to raw or downloaded data is a cleaner, not an edit to the file. `data/interim/clean/` is for cheap per-file fixes; anything slow or that combines files is a step writing to `data/interim/<step>/`, and a final output goes in `data/product/<output>/`.
- Third-party data that can be downloaded is a source in `scripts/download/`, never a file someone fetches by hand into `data/raw/`.
- Notebooks only read (from `data/interim/` and `data/product/`) and never write outputs: once something in one is needed by a later step, it becomes a script with a make target.
- Things in `data/interim/` or `data/product/` that are slow or costly to regenerate (paid APIs, hours of compute) and files holding the user's answers go in `KEEP`, so `make clean` spares them. `make purge` removes everything, downloads included.
- Write each output under a temporary name and rename it, so an interrupted run leaves nothing half-written. Long steps skip what's already done, so they can simply be rerun.
- Python packages are managed with uv: pin each one in `pyproject.toml` (`dependencies`, or the `dev` group for tools that build no outputs), with a comment saying which target needs it. `make venv` syncs `.venv` and updates `uv.lock`; commit `uv.lock` with the change. List system packages in `apt-requirements.txt`, with the same comment.
- After changing code, run `make lint` (ruff, settings in `pyproject.toml`; `make format` fixes what it can) and `make test`. Give each new cleaner, indexer and download source a test in `tests/`.
- Settings are managed with pydantic-settings in `scripts/settings.py`: each one is a typed field there, and its default is in `settings.yaml`, with a comment saying what it's for. Scripts read them with `from settings import settings`, never with their own constants, `argparse` defaults, `os.environ` or config files. To add one, add the field and its default in the same commit. `SETTINGS_<NAME>=<value>` overrides one for a run.
{% else %}
- The Makefile is the entry point for setting up and checking the project: every task has a target, and the header comment lists them. Keep it current.
- Python packages are managed with uv: pin each one in `pyproject.toml` (`dependencies` for what the package needs at run time, the `dev` group for tools), with a comment saying what needs it. `make venv` syncs `.venv` and updates `uv.lock`; commit `uv.lock` with the change. List system packages in `apt-requirements.txt`, with the same comment.
- After changing code, run `make lint` (ruff, settings in `pyproject.toml`; `make format` fixes what it can) and `make test`. Every change in behaviour comes with a test in `tests/`.
- Settings are managed with pydantic-settings in `src/{{ cookiecutter.project_slug }}/settings.py`: each one is a typed field there, and its default is in `settings.yaml`, with a comment saying what it's for. Code reads them with `from {{ cookiecutter.project_slug }}.settings import settings`, never with its own constants, `argparse` defaults, `os.environ` or config files. To add one, add the field and its default in the same commit. `SETTINGS_<NAME>=<value>` overrides one for a run.
{% endif %}
{% if cookiecutter.ml %}
- Every script that trains a model does it inside `start_run()` from `scripts/tracking.py`, which logs it to MLflow with the settings under `mlflow:` in `settings.yaml`: autolog records params, metrics and the model; log anything else with `mlflow.log_*`. Don't write models to files of your own. Runs go to `data/interim/mlflow/` (in `KEEP`) unless `mlflow.tracking_uri` names a server; `make mlflow-ui` browses them.
{% endif %}
- Secrets never go on a command line (visible in `ps`), in the repo or in `settings.yaml`. Each one is a `SecretStr | None = None` field in {% if cookiecutter.kind == "data" %}`scripts/settings.py`{% else %}`src/{{ cookiecutter.project_slug }}/settings.py`{% endif %}, which reads it from the system keyring (service `secrets`, the field name as the username), or from `~/.secrets/<field>` where there's no keyring. The user stores one with `make secret`, which is interactive: it asks for the name and the value, and adds a new secret's field to `settings.py` itself; never read, print or log a secret's value yourself, and don't try to get around the rules that block it (`docs/agent-setup.md`).
{% if cookiecutter.kind == "data" %}
- Hidden files are ignored throughout.
- No whitespace in file or directory names anywhere, `data/raw/` included: make can't handle it. `make clean-data` stops on any it finds in `data/raw/` and prints the `scripts/rename_spaces.py` command to fix it at the source. That renames the original data (with an undo log), so the user runs it, never you.
{% endif %}
