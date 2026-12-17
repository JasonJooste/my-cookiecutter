# my-cookiecutter

A [cookiecutter](https://cookiecutter.readthedocs.io) template for data projects built around a Makefile.

```
pipx run cookiecutter ~/Documents/projects/my-cookiecutter
```

It asks which coding agent will work on the project, and any more besides (comma-separated, default `no`): `claude-code`, `codex`, `opencode`, `cursor`, `gemini-cli` or `other`. Every project gets `AGENTS.md`, the conventions any agent reads (and a `CLAUDE.md` that imports it, for Claude Code). `hooks/post_gen_project.py` holds one list of what agents may not do (rename the raw data, skip the doc checks, read secrets, edit `data/raw/` and the other protected paths, or their own rules) and writes it into each chosen agent's own file: `.claude/settings.json`, `.codex/rules/project.rules`, `opencode.json` or `.cursor/cli.json`. Each format can enforce only some of the list; `docs/agent-setup.md` says what's left to each. Gemini CLI has no working project-level rules and `other` has no known format, so for those it prints the steps to do by hand (and writes them into `docs/agent-setup.md`).

It also asks what kind of project it is:
- **data** (the default): a pipeline from raw data to outputs, everything below.
- **software**: a Python package in `src/<slug>/`, installed into `.venv` in editable mode, with `settings.py` inside it. It has none of the data pipeline (no `data/`, mounts, cleaners, indexers or notebooks). It keeps the rest: uv, ruff and pytest (`make` lints and tests), settings and secrets, the SRS/SDD workflow and its git hooks, and `AGENTS.md` and the agents' deny rules for secrets. ML tracking is for data projects only: asking for it with software stops generation.

A data project has, with all its data under `data/`:
- `data/raw/`: source data, only ever read. Directories kept outside the repo are bind-mounted read-only (`make mounts` asks where they live; every make run mounts them). They're mounted in the hidden `.mounts/`, with a symlink at each mount point, so they stay out of the file manager's sidebar. Their config stays out of git.
- `data/external/`: third-party data, downloaded once by `make external`. Each source is a module in `scripts/download/` with a `download(dst)` function, written into a hidden directory and renamed into `data/external/<source>/` when it's done. `make clean` spares it.
- `data/interim/`: intermediate outputs, one directory per step.
  - `data/interim/clean/`: `data/raw/` and `data/external/` (as `clean/external/`) made ready to use. Cleaners in `scripts/clean/` rewrite the files they claim; everything else is a symlink back to its source. Stale files are pruned, and `clean/.sources.csv` records each file's source.
  - `data/interim/index/`: `files.csv` lists every file in `clean/` with its source, cleaner, size and mtime. Each indexer in `scripts/index/` adds its own CSV, rebuilt only for changed files.
- `data/product/`: the final outputs.
- `make clean` for what's quick to rebuild, `make purge` for everything, including the outputs listed in `KEEP` and the downloads.
- Python packages managed with uv: pinned in `pyproject.toml`, locked in `uv.lock`, installed into `.venv` by `make venv`, which also puts `scripts/` on the venv's path. `make apt` installs the system packages in `apt-requirements.txt`.
- `make lint` and `make format` (ruff, configured in `pyproject.toml`), and `make test` (pytest), with tests of the examples and the build steps in `tests/`.
- `notebooks/` for exploring, named the Cookiecutter Data Science way (`1.0-jqp-description.ipynb`). `make hooks` sets up nbstripout as a git filter, so outputs never get committed.
- Settings managed with pydantic-settings: the defaults in `settings.yaml`, each one's type in `scripts/settings.py`, which every script imports. `SETTINGS_<NAME>` environment variables override them. Secrets (`SecretStr` fields) come from the system keyring (`make secret` asks which one, adds a new one's field to `settings.py`, and prompts for the value without showing it, so nothing reaches shell history) or, where there's no keyring, from `~/.secrets/<name>`; coding agents are denied reading either.
- If you answer yes to "Will it train ML models?": MLflow tracking for training runs (`scripts/tracking.py`): `with start_run(name):` logs params, metrics and the model with autolog, to a local SQLite store in `data/interim/mlflow/` (in `KEEP`; `make mlflow-ui` browses it) or to the server in `settings.yaml`, whose defaults are under `mlflow:`. Each run also records the git commit, whether the tree was dirty and the settings.
- `make help` prints the pipeline comment at the top of the Makefile.
- `AGENTS.md` with the conventions, for any coding agent, and deny rules for the agents chosen (below).
- The requirements and design workflow from servemi: `CONTRIBUTING.md` is the standard guide to the vision SRS and SDD, the `main` → `<phase>` → `<phase>-<feature>` branches and the requirements and design documents each phase gets (plans nest two levels; feature branches are implementation only). `docs/vision_requirements.md` and `docs/vision_design.md` are made from jam01's guided templates, vendored in `docs/des_req_templates/`; design decisions are MADR records (4.0.0, vendored too), one file each in `docs/decisions/`, which the design documents list in their §4; phase documents go in `docs/branches/` as `<phase>_requirements.md` and `<phase>_design.md`, and also hold the phase's progress, so there's no separate plan. To change the standard, change it here, not in a project.
- Git hooks (`scripts/git-hooks/`, turned on by `make hooks`) that have an LLM check the documents: each one the first time it's committed finished (no `➥` template guidance left), and each merge into a phase or `main` against the vision and the phase's documents. The model is called through simonw's [llm](https://llm.datasette.io), a dev dependency, so any provider works through its plugin; `git config docs.checkModel` and `docs.reviewModel` pick the models (`git config llm.command` swaps in any other command).

## Design decisions

- **One template, two kinds.** Software projects are made from the same files as data projects, so a change to the shared parts (docs workflow, settings, tooling) reaches both. Rendered files branch on `kind`; the post-generation hook deletes the data-only files and moves `settings.py` into the package, as `scripts/` isn't rendered.
- **The layout follows Cookiecutter Data Science's.** Everything is under `data/`, as in CCDS, so code and data never mix at the top level. `raw → interim → product` is CCDS's `raw → interim → processed`, with the last stage named for what it is; `clean/` is the first step in `interim/`, for per-file fixes. Downloads are CCDS's `external/`, kept out of `raw/` because `raw/` is read-only and mounted, and because what can be downloaded again shouldn't need backing up.

- **Raw data mounts live in a hidden directory, with a symlink at each mount point.** Mounted at the mount point itself, each one showed up in the file manager's sidebar, as GVfs lists FUSE mounts under the home directory. `x-gvfs-hide` is the usual fix, but bindfs is built against libfuse 2, which rejects `x-` options, and the flag only takes effect through `mount(8)` and `/etc/fstab`, which need sudo for every mount. GVfs leaves out mounts below a hidden directory, so `scripts/mounts.py` mounts `data/raw/diary` at `.mounts/diary` and makes `data/raw/diary` a symlink to it. Scripts follow the symlink, as `visible_files` already followed links. Projects mounted the old way: `make unmount`, then `make mount`.

## Evaluating the reviewer

The reviewer of document changes (`check_docs.py`) is a classifier: it passes changes that only add, and fails those that weaken. `make eval-reviewer` measures it on `evals/reviewer/cases.json`, edits to the finished documents in `evals/reviewer/base/` labelled with the verdict they should get, running each through the template's own hook code so the model gets exactly the prompt a project would send. Each case runs 3 times, and it reports false passes (weakening changes let through: the number that matters), false fails (harmless changes stopped), and flips between runs. It uses `llm` from the PATH (`uv tool install llm --with llm-<provider>`): `make eval-reviewer ARGS="--model <model>"`; a run costs a model call per case per run.

Every project logs its checks' prompts and verdicts in `.git/doc-review/`. `python3 evals/run_reviewer.py import <project>` copies its reviews into `evals/reviewer/logged/`, to be labelled (`"expected": "PASS"` or `"FAIL"`) and measured with the rest. Rerun it after changing the reviewer's prompt or model.
