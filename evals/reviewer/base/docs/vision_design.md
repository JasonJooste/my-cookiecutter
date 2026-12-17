# Software Design Description
## For Photo Archive — Vision

## 3. Design Views

- ID: 001-pipeline
- Title: Pipeline
- Viewpoint: Composition
- Representation: Photos are read from `data/interim/clean/photos/` (symlinks to `data/raw/photos/`), indexed by an exiftool indexer into `data/interim/index/photos.csv`, grouped into duplicates by `scripts/duplicates.py` (SHA-256 of the decoded pixels) into `data/interim/duplicates/`, and exported per year into `data/product/by_year/`. Implements REQ-FUNC-001, REQ-FUNC-002, REQ-FUNC-003; follows D-001.

## 4. Decisions

| ID | Decision | Status |
|----|----------|--------|
| [D-001](decisions/D-001-hash-decoded-pixels.md) | Compare photos by a hash of their decoded pixels | accepted |
