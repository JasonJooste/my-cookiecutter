#!/usr/bin/env python3
"""Download third-party data into data/external/, one directory per source.

Usage: build_external.py

Sources are the modules in scripts/download/ whose names don't start with _
(those are helpers they can import). Each one has

  def download(dst):            writes the source's files into the directory dst

and its files end up in data/external/<name>/. Downloading goes to a hidden directory
beside it, renamed into place once download() returns, so an interrupted or failed
download leaves nothing behind. A source that's already there is skipped: delete
its directory to download it again. Nothing else touches data/external/: make clean
spares it, make purge removes it, and nothing is deleted when a source's module is.

build_clean.py reads data/external/ as well as data/raw/, so everything here shows up in
data/interim/clean/external/, where cleaners can claim it like any raw file.
"""

import shutil
import sys
import traceback

from repo import BASE_DIR, EXTERNAL, EXTERNAL_DIR, load_plugins

SOURCES = BASE_DIR / "scripts/download"


def main():
    if len(sys.argv) != 1:
        sys.exit(__doc__.split("\n\n")[1])
    sources = load_plugins(SOURCES)
    for name, m in sources.items():
        if not hasattr(m, "download"):
            sys.exit(f"scripts/download/{name}.py needs download(dst)")

    EXTERNAL.mkdir(parents=True, exist_ok=True)
    failed = []
    for name, module in sources.items():
        dst = EXTERNAL / name
        if dst.exists():
            continue
        tmp = EXTERNAL / f".tmp.{name}"
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir()
        print(f"{name}: downloading into {EXTERNAL_DIR}/{name}/")
        try:
            module.download(tmp)
        except Exception:
            print(f"{name} failed:", file=sys.stderr)
            traceback.print_exc()
            shutil.rmtree(tmp, ignore_errors=True)
            failed.append(name)
            continue
        tmp.rename(dst)

    orphans = sorted(p.name for p in EXTERNAL.iterdir() if not p.name.startswith(".") and p.name not in sources)
    if orphans:
        print(f"{EXTERNAL_DIR}/ has directories no source makes (delete them once done with): {' '.join(orphans)}")
    if failed:
        sys.exit(f"{len(failed)} failed: {' '.join(failed)}")


if __name__ == "__main__":
    main()
