# {{ cookiecutter.project_name }}: {{ cookiecutter.description }}
#
#   raw/...                    source data, only ever read: small files tracked in git,
#                              the rest mounted read-only from outside the repo
#   external/<source>/...      third-party data, downloaded by scripts/download/<source>.py
#                              once, then kept                                    (make external)
#     -> clean/...             raw/ and external/ (as clean/external/), ready to use: what a
#                              cleaner in scripts/clean/ claims is rewritten, the rest are
#                              symlinks to the source                             (make clean-data)
#     -> interim/index/files.csv, <indexer>.csv: every file in clean/, where it came
#                              from, and what's in it, from scripts/index/        (make index)
#     -> product/...           the final outputs, what the project is for
#
#   Add a line here for each output: what it's made from, and its make target.
#   Steps along the way write to interim/<step>/; the final outputs go in product/.
#
#   Raw data kept outside the repo is bind-mounted read-only at the paths in
#   mounts.toml (make mounts to set up, make mount / unmount): each raw/ mount
#   point is a symlink to the mount in the hidden .mounts/, which keeps it out
#   of the file manager's sidebar. The config and mount points are local to
#   this machine and never committed.
#   Every make run first mounts any that aren't mounted yet.
#
#   Settings: defaults in settings.yaml, typed and loaded by scripts/settings.py
#   (pydantic-settings). SETTINGS_<NAME>=<value> make ... overrides one for a run.
#   Secrets are read from the system keyring (make secret asks for one and stores it),
#   or from ~/.secrets/<name> where there's no keyring.
#
{% if cookiecutter.ml %}
#   interim/mlflow/            MLflow's local store: each training run's params, metrics and
#                              model (scripts/tracking.py; make mlflow-ui to browse it). In KEEP.
#
{% endif %}
#   make hooks turns on the git hooks that check the SRS and SDD (see CONTRIBUTING.md).
#
#   make clean removes what's quick to rebuild: clean/, interim/ and product/, but not
#   what KEEP lists or the downloads in external/. make purge removes all of it.
#
# Hidden files are ignored throughout. Names have no whitespace, raw/ included:
# make can't handle it. scripts/rename_spaces.py renames raw data at its source.

# Mount any raw data that isn't mounted yet, before anything looks for it.
# A failure doesn't stop make, so targets that don't need it still build.
ifeq ($(filter help hooks mounts mount unmount mount-status apt secret{% if cookiecutter.ml %} mlflow-ui{% endif %},$(MAKECMDGOALS)),)
$(shell python3 scripts/mounts.py mount >&2)
endif

# Python tools come from .venv, rebuilt whenever requirements.txt changes
VENV := .venv
PY   := $(VENV)/bin/python

.PHONY: all help hooks venv apt mounts mount unmount mount-status secret{% if cookiecutter.ml %} mlflow-ui{% endif %} external clean-data index clean purge
.DELETE_ON_ERROR:

all: index

# The comment at the top of this file
help:
	@sed -n '/^#/!q; s/^# \{0,1\}//p' Makefile

venv: $(VENV)/.installed

$(VENV)/.installed: requirements.txt
	python3 -m venv $(VENV)
	$(PY) -m pip install --quiet --upgrade pip
	$(PY) -m pip install --quiet -r requirements.txt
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

# The doc checks in scripts/git-hooks/ (CONTRIBUTING.md). Git config isn't cloned, so run this in
# every clone. No fast-forward merges: they skip the merge hook. Pulls still fast-forward.
hooks:
	git config core.hooksPath scripts/git-hooks
	git config merge.ff false
	git config pull.ff true

# Asks where each mount comes from; writes mounts.toml
mounts:
	@python3 scripts/mounts.py configure

mount: apt
	@python3 scripts/mounts.py mount

unmount:
	@python3 scripts/mounts.py unmount

mount-status:
	@python3 scripts/mounts.py status

# Store a secret in the system keyring, where settings.py finds it. It asks which secret, and
# adds a new one's field to settings.py; the value is typed at a prompt that doesn't show it.
# Nothing goes on the command line, so nothing reaches shell history or ps.
secret: | $(VENV)/.installed
	@$(PY) scripts/settings.py store-secret

{% if cookiecutter.ml %}
# Browse the training runs and models in interim/mlflow/
mlflow-ui: | $(VENV)/.installed
	@$(PY) scripts/tracking.py ui

{% endif %}
# Always run: the script skips sources already downloaded
external: | $(VENV)/.installed
	@$(PY) scripts/build_external.py

# Always run: the script itself skips what's up to date
clean-data: external | $(VENV)/.installed
	@$(PY) scripts/build_clean.py

# Always run after clean-data: rows for unchanged files are reused
index: clean-data
	@$(PY) scripts/build_index.py interim/index

# Outputs make clean keeps, as paths in interim/ or product/: slow to regenerate, or your answers
KEEP :={% if cookiecutter.ml %} interim/mlflow{% endif %}


clean:
	rm -rf clean
	find interim product -mindepth 1 -maxdepth 1 $(KEEP:%=-not -path %) -exec rm -rf {} + 2>/dev/null || true

# Remove everything, kept outputs and downloads included
purge:
	rm -rf clean interim product external
