# {{ cookiecutter.project_name }}: {{ cookiecutter.description }}
#
{% if cookiecutter.kind == "data" %}
#   Everything the pipeline reads and writes is under data/:
#
#   data/raw/...               source data, only ever read: small files tracked in git,
#                              the rest mounted read-only from outside the repo
#   data/external/<source>/... third-party data, downloaded by scripts/download/<source>.py
#                              once, then kept                                    (make external)
#     -> data/interim/clean/...  data/raw/ and data/external/ (as .../clean/external/), ready
#                              to use: what a cleaner in scripts/clean/ claims is rewritten,
#                              the rest are symlinks to the source                (make clean-data)
#     -> data/interim/index/files.csv, <indexer>.csv: every file in data/interim/clean/,
#                              where it came from, and what's in it, from scripts/index/
#                                                                                 (make index)
#     -> data/product/...      the final outputs, what the project is for
#
#   Add a line here for each output: what it's made from, and its make target.
#   Steps along the way write to data/interim/<step>/; the final outputs go in data/product/.
#
#   Raw data kept outside the repo is bind-mounted read-only at the paths in
#   mounts.toml (make mounts to set up, make mount / unmount): each data/raw/ mount
#   point is a symlink to the mount in the hidden .mounts/, which keeps it out
#   of the file manager's sidebar. The config and mount points are local to
#   this machine and never committed.
#   Every make run first mounts any that aren't mounted yet.
#
#   Settings: defaults in settings.yaml, typed and loaded by scripts/settings.py
#   (pydantic-settings). SETTINGS_<NAME>=<value> make ... overrides one for a run.
{% else %}
#   The package is src/{{ cookiecutter.project_slug }}/, installed into .venv in editable mode.
#   make (all) installs it, then lints and tests it.
#
#   Add a line here for each target you add: what it does.
#
#   Settings: defaults in settings.yaml, typed and loaded by
#   src/{{ cookiecutter.project_slug }}/settings.py (pydantic-settings). SETTINGS_<NAME>=<value>
#   overrides one for a run.
{% endif %}
#   Secrets are read from the system keyring (make secret asks for one and stores it),
#   or from ~/.secrets/<name> where there's no keyring. make llm-key stores the doc checks' API key
#   for llm (scripts/git-hooks/llm.py) in the keyring too.
#
{% if cookiecutter.ml %}
#   data/interim/mlflow/       MLflow's local store: each training run's params, metrics and
#                              model (scripts/tracking.py; make mlflow-ui to browse it). In KEEP.
#
{% endif %}
#   Python packages: pyproject.toml, locked in uv.lock, installed into .venv by uv (make venv).
#   make lint checks the code with ruff, make format fixes what it can, make test runs tests/.
{% if cookiecutter.kind == "data" %}
#   notebooks/ is for exploring: make hooks also strips their outputs on commit.
{% endif %}
#
#   make hooks turns on the git hooks that check the SRS and SDD (see CONTRIBUTING.md).
#   make approve-docs approves staged changes to finished documents that the hooks stop: yours to run.
#
{% if cookiecutter.kind == "data" %}
#   make clean removes what's quick to rebuild: data/interim/ (clean/ included) and
#   data/product/, but not what KEEP lists or the downloads in data/external/.
#   make purge removes all of it. data/raw/ is never touched.
#
# Hidden files are ignored throughout. Names have no whitespace, data/raw/ included:
# make can't handle it. scripts/rename_spaces.py renames raw data at its source.

# Mount any raw data that isn't mounted yet, before anything looks for it.
# A failure doesn't stop make, so targets that don't need it still build.
ifeq ($(filter help hooks approve-docs venv lint format test mounts mount unmount mount-status apt secret llm-key{% if cookiecutter.ml %} mlflow-ui{% endif %},$(MAKECMDGOALS)),)
$(shell python3 scripts/mounts.py mount >&2)
endif

# Python tools come from .venv, which uv syncs whenever pyproject.toml or uv.lock changes.
# It also puts scripts/ on the venv's path, so tests and notebooks can import from it.
{% else %}
#   make clean removes caches and build output; make purge removes .venv too.

# The package and its tools are in .venv, which uv syncs whenever pyproject.toml or uv.lock changes.
{% endif %}
VENV := .venv
PY   := $(VENV)/bin/python

{% if cookiecutter.kind == "data" %}
.PHONY: all help hooks approve-docs venv apt lint format test mounts mount unmount mount-status secret llm-key{% if cookiecutter.ml %} mlflow-ui{% endif %} external clean-data index clean purge
{% else %}
.PHONY: all help hooks approve-docs venv apt lint format test secret llm-key clean purge
{% endif %}
.DELETE_ON_ERROR:

{% if cookiecutter.kind == "data" %}
all: index
{% else %}
all: lint test
{% endif %}

# The comment at the top of this file
help:
	@sed -n '/^#/!q; s/^# \{0,1\}//p' Makefile

venv: $(VENV)/.installed

$(VENV)/.installed: pyproject.toml $(wildcard uv.lock)
	@command -v uv >/dev/null || { echo "make venv needs uv: pipx install uv," \
	  "or see https://docs.astral.sh/uv/getting-started/installation/"; exit 1; }
	uv sync --quiet
{% if cookiecutter.kind == "data" %}
	@echo "$(CURDIR)/scripts" > "$$($(PY) -c 'import sysconfig; print(sysconfig.get_path("purelib"))')/project_scripts.pth"
{% endif %}
	@touch $@

# System packages from apt-requirements.txt; only asks for sudo if some are missing
APT_PACKAGES := $(shell sed 's/\#.*//' apt-requirements.txt)

apt:
	@missing=$$(for p in $(APT_PACKAGES); do \
	  dpkg-query -W -f='$${Status}' $$p 2>/dev/null | grep -q 'ok installed' || echo $$p; done); \
	if [ -n "$$missing" ]; then \
	  echo "Installing missing system packages from apt-requirements.txt (needs sudo):"; \
	  for p in $$missing; do grep "^$$p\b" apt-requirements.txt | sed 's/^/  /'; done; \
	  sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -q $$missing; fi

{% if cookiecutter.kind == "data" %}
# The doc checks in scripts/git-hooks/ (CONTRIBUTING.md), and nbstripout, which strips notebook
# outputs as they're committed (.gitattributes; it needs make venv). Git config isn't cloned, so
# run this in every clone. No fast-forward merges: they skip the merge hook. Pulls still fast-forward.
{% else %}
# The doc checks in scripts/git-hooks/ (CONTRIBUTING.md). Git config isn't cloned, so run this in
# every clone. No fast-forward merges: they skip the merge hook. Pulls still fast-forward.
{% endif %}
hooks:
	git config core.hooksPath scripts/git-hooks
	git config merge.ff false
	git config pull.ff true
{% if cookiecutter.kind == "data" %}
	git config filter.nbstripout.clean "$(PY) -m nbstripout"
	git config filter.nbstripout.smudge cat
	git config filter.nbstripout.required true
	git config diff.ipynb.textconv "$(PY) -m nbstripout -t"
{% endif %}

# Check the code with ruff; format fixes what it can
lint: | $(VENV)/.installed
	@$(PY) -m ruff check
	@$(PY) -m ruff format --check

format: | $(VENV)/.installed
	@$(PY) -m ruff format
	@$(PY) -m ruff check --fix

test: | $(VENV)/.installed
	@$(PY) -m pytest

{% if cookiecutter.kind == "data" %}
# Asks where each mount comes from; writes mounts.toml
mounts:
	@python3 scripts/mounts.py configure

mount: apt
	@python3 scripts/mounts.py mount

unmount:
	@python3 scripts/mounts.py unmount

mount-status:
	@python3 scripts/mounts.py status

{% endif %}
# Approve the staged changes to the requirements, design and decision documents that change existing
# IDs or that the reviewer stopped. The user's step: it shows the changes and asks for a reason.
approve-docs:
	@python3 scripts/git-hooks/approve_docs.py

# Store a secret in the system keyring, where settings.py finds it. It asks which secret, and
# adds a new one's field to settings.py; the value is typed at a prompt that doesn't show it.
# Nothing goes on the command line, so nothing reaches shell history or ps.
secret: | $(VENV)/.installed
{% if cookiecutter.kind == "data" %}
	@$(PY) scripts/settings.py store-secret
{% else %}
	@$(PY) -m {{ cookiecutter.project_slug }}.settings store-secret
{% endif %}

# Store the API key of the doc checks' model (llm) in the system keyring. It asks which key, and
# its value, unseen.
llm-key: | $(VENV)/.installed
	@$(PY) scripts/git-hooks/llm_keyring.py set-key

{% if cookiecutter.ml %}
# Browse the training runs and models in data/interim/mlflow/
mlflow-ui: | $(VENV)/.installed
	@$(PY) scripts/tracking.py ui

{% endif %}
{% if cookiecutter.kind == "data" %}
# Always run: the script skips sources already downloaded
external: | $(VENV)/.installed
	@$(PY) scripts/build_external.py

# Always run: the script itself skips what's up to date
clean-data: external | $(VENV)/.installed
	@$(PY) scripts/build_clean.py

# Always run after clean-data: rows for unchanged files are reused
index: clean-data
	@$(PY) scripts/build_index.py data/interim/index

# Outputs make clean keeps, as paths in data/interim/ or data/product/: slow to regenerate, or your answers
KEEP :={% if cookiecutter.ml %} data/interim/mlflow{% endif %}


clean:
	find data/interim data/product -mindepth 1 -maxdepth 1 $(KEEP:%=-not -path %) -exec rm -rf {} + 2>/dev/null || true

# Remove everything, kept outputs and downloads included
purge:
	rm -rf data/interim data/product data/external
{% else %}
clean:
	rm -rf .ruff_cache .pytest_cache dist
	find . -name __pycache__ -not -path './.venv/*' -prune -exec rm -rf {} +

purge: clean
	rm -rf $(VENV)
{% endif %}
