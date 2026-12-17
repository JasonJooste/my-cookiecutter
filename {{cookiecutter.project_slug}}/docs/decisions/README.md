# Decisions

Every significant architectural or design decision is a record here, in the
[MADR](https://adr.github.io/madr/) format (Markdown Architectural Decision Records, 4.0.0), one
file per decision. The design documents don't hold decisions: they list the ones they depend on in
their §4 (below).

- **Name:** `D-nnn-<short-title>.md`, e.g. `D-007-store-runs-in-sqlite.md`, headed
  `# D-nnn: <title>`. IDs are unique across the whole project and never reused.
- **Template:** copy one from [`../des_req_templates/MADR/`](../des_req_templates/MADR/).
  `adr-template.md` has every section, with guidance, for a decision weighing several options;
  `adr-template-minimal.md` has only the required ones, for a small decision. The `-bare` variants
  are the same without the guidance.
- **Status:** every record starts with front matter holding at least a `status:` line, even one made
  from a minimal template, which has none:
  ```
  ---
  status: proposed
  date: 2026-01-31
  ---
  ```
  The status is `proposed`, `accepted`, `rejected`, `deprecated` or `superseded by D-nnn`. The doc
  check reviews a decision the first time it's committed `accepted` (CONTRIBUTING.md, "Automatic
  checks").
- **Links:** cite the requirement IDs the decision serves, and the decision IDs it builds on, in its
  context or under More Information. Design views cite the decisions they follow.
- **Changes:** once accepted, a decision isn't rewritten or deleted. A new decision supersedes it:
  the new one says what it supersedes, and the old one's status becomes `superseded by D-nnn`.
- **Rejected options** are a decision's Considered Options. A proposal turned down as a whole is
  still recorded, with status `rejected`, so it isn't proposed again without new reasons.

## Section 4 of a design document

The vision SDD's §4 is this, and so is every phase design document's: replace the template's own
§4 with it when you make one from `sdd-template.md`.

<!-- sdd-section-4:start -->
## 4. Decisions
💬 _Lists the significant architectural and design decisions this design depends on. Each one is a MADR record in `docs/decisions/`, which has its context, the options weighed and the reasons._

➥ Add a row for each decision this design depends on: its ID, title and status, linking to its record in `docs/decisions/`. Write new decisions there, not here (see `docs/decisions/README.md`).

| ID | Decision | Status |
|----|----------|--------|
<!-- sdd-section-4:end -->
