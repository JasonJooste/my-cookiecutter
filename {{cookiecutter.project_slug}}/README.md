# {{ cookiecutter.project_name }}

{{ cookiecutter.description }}

## Setup

```
make apt       # system packages (asks for sudo only if some are missing)
make mounts    # where each raw data directory lives on this machine
make           # mount, clean and index
make help      # what the pipeline builds, and the target for each output
```

Raw data kept outside the repo is mounted read-only in the hidden `.mounts/`, and each mount point under `raw/` is a symlink to it, so the mounts stay out of the file manager's sidebar. `make unmount` removes the symlinks too.

`make clean` removes what's quick to rebuild; `make purge` removes all generated output. See `CLAUDE.md` for the layout and conventions.
