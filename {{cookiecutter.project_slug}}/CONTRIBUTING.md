# Contributing

> **This is the standard workflow.** It comes from the project template (`my-cookiecutter`) and is
> the same in every project made from it. Don't change it here: change it in the template. Rules
> that only apply to this project go under [Project-specific rules](#project-specific-rules) at the end.

This guide covers how the requirements (SRS) and design (SDD) documents and the branches fit
together.

- [Documents](#documents)
- [Branches](#branches)
- [Phase documents](#phase-documents)
- [Feature branches](#feature-branches)
- [Decisions](#decisions)
- [Keeping documents aligned](#keeping-documents-aligned)
- [IDs and open questions](#ids-and-open-questions)
- [Commits](#commits)
- [Automatic checks](#automatic-checks)
- [Project-specific rules](#project-specific-rules)

## Documents

Plans nest **two levels deep**: the vision, and one plan per phase. Nothing below a phase has
documents of its own.

```
docs/
├── README.md                  what each document is for, template credits
├── vision_requirements.md     the vision SRS: what the project must do, every phase
├── vision_design.md           the vision SDD: how it will be built
├── decisions/                 one MADR record per design decision: D-nnn-<title>.md
├── des_req_templates/         jam01's SRS and SDD templates and the MADR templates, vendored
└── branches/                  one requirements + design pair per phase branch
    ├── <phase>_requirements.md
    └── <phase>_design.md
```

The **vision documents** describe the whole long-term plan. They live on `main` and are expected to
change as we learn. Every requirement is tagged with the phase it belongs to (`MVP`, `P2`, …, `Vision`)
in the SRS's apportioning section (§2.6).

## Branches

Branches nest in three levels, but only the top two have documents:

```
main                      vision_requirements.md, vision_design.md
└── mvp                   branches/mvp_requirements.md, branches/mvp_design.md
    └── mvp-dashboard     no documents: implements part of the mvp documents
```

- A **phase branch** (`mvp`, `p2`, …) starts from `main` and merges back into it when the phase is
  done.
- A **feature branch** starts from its phase branch and merges back into it. It's named
  `<phase>-<feature>`, not `<phase>/<feature>`: git can't have a branch `mvp` and a branch `mvp/…`
  at the same time.
- Don't nest deeper than this.

## Phase documents

Every **phase branch** gets its own requirements and design document, made from the guided templates
in [`docs/des_req_templates/`](docs/des_req_templates/) (`srs-template.md`, `sdd-template.md`), as
`docs/branches/<phase>_requirements.md` and `<phase>_design.md`. They're written on the phase branch
when it starts. Replace the design document's §4 with the one in
[`docs/decisions/README.md`](docs/decisions/README.md): decisions are records of their own, and §4
lists them.

The phase documents **fill in the gaps** that the vision leaves open for that phase:

- **Requirements:** which vision requirements the phase covers (the ones tagged with it in §2.6),
  cited by ID (`REQ-FUNC-007`), with the details the vision leaves out, such as acceptance
  criteria, exact limits and edge cases.
- **Design:** what the vision marks as illustrative or left to a phase, such as exact field names,
  module layout and error messages, plus the decisions taken while building it (as records in
  `docs/decisions/`, listed in its §4).

A phase document doesn't repeat the vision. It cites the vision by ID and adds detail.

Write the phase documents before the implementation and keep them up to date while you work. They
are also the phase's plan, so there is no separate one:

- **Progress:** a status line at the top of each document says where the phase stands (draft, in
  progress with which features are done and which remain, merged). When the phase is merged, its
  documents stay, with the status line saying so.
- **Decided against:** options weighed and rejected are recorded in the decision records, with the
  reason (see [Decisions](#decisions)).
- **Verification:** how each requirement is checked goes in the requirements document's verification
  section (§4).

## Feature branches

A feature branch is implementation only. Its scope is the requirements in the phase documents it
implements, named in its first commit or pull request by ID. Whatever the work settles that the phase
documents leave open (a field name, an error message, a decision) goes into the phase documents in
the same branch, along with the status line's progress.

## Decisions

Every significant architectural or design decision is a [MADR](https://adr.github.io/madr/) record
in `docs/decisions/`, named `D-nnn-<short-title>.md` and made from a template in
`docs/des_req_templates/MADR/`. A decision belongs to no single document: the vision SDD and each
phase design document list, in their §4, the decisions they depend on. `docs/decisions/README.md`
has the details:

- Each record starts with front matter holding its `status:` (`proposed`, `accepted`, `rejected`,
  `deprecated` or `superseded by D-nnn`), even one made from a minimal template.
- It cites the requirement IDs it serves and the decisions it builds on.
- An accepted decision isn't rewritten or deleted: a new one supersedes it, saying so, and the old
  one's status becomes `superseded by D-nnn`.
- Options weighed and rejected are its Considered Options; a proposal turned down as a whole is kept
  with status `rejected`.

Write a decision when there was a real choice, between options someone could reasonably have
picked, that would be costly to reverse or that a later reader would otherwise question. Small
choices are just detail in the design documents.

## Keeping documents aligned

The vision, the phase documents and the code must never contradict each other. If they disagree,
update one of them until they agree, in the branch where the disagreement came up, before it is
merged:

- If the **phase is right** (the work showed the vision was wrong or incomplete), change the vision
  documents. Record the change as a decision (a new D-nnn in `docs/decisions/`, superseding any it
  replaces, and listed in the vision SDD's §4) and add a row to their revision history.
- If the **vision is right**, change the phase documents and the implementation.

Detail that only matters to one phase stays in the phase documents. Anything that changes what the
project does, or how it fits together, goes into the vision.

## IDs and open questions

- **Requirement IDs** (`REQ-<AREA>-<NNN>`, as the SRS template's §3 defines them, e.g. `REQ-FUNC-007`) and **decision IDs** (`D-nnn`)
  are unique and never reused. Design views and decisions cite the requirement IDs they implement. A
  requirement that is dropped or replaced keeps a struck-through row that points to what replaced it.
- **Open questions** are marked `❓ OPEN-nnn` where they arise and listed in the document's appendix.
  Close them by recording the answer (and a decision, if options were weighed) and removing the
  marker.

## Commits

A commit is the unit of ID stability. Between commits a draft can be rewritten freely, including
renumbering. Before committing, compare the documents with the last commit: every ID that existed
there and has gone or changed needs its struck-through row or an old → new mapping.

Use an imperative subject line and a body that explains why.

## Automatic checks

Git hooks in `scripts/git-hooks/` have an LLM check the documents. `make hooks` turns them on; it
runs when the project is made, and needs running again in every new clone.

- **On commit:** a requirements or design document is checked the first time it's committed
  finished, that is with no template guidance (`➥` lines) left in it. It's checked against its
  partner, if that's finished too, and a phase's documents against the vision: contradictions, and
  IDs cited that don't exist. A decision record is checked the first time it's committed with status
  `accepted`, against the vision and the documents that cite it. The decisions a document cites go
  along with it. Later changes go through the gate below, and the merge check.
- **Changes to finished documents:** once a document is finished (no `➥` left; a decision once
  accepted), changing it is gated before the checks above. A change that alters or removes an
  existing ID (the block under its `ID:` line, or an accepted decision record) stops the commit
  until the user approves it with `make approve-docs`. That shows the staged changes and asks for a
  reason, and the approval covers exactly those changes: an edit after it needs approving again. The
  commit then gets a `Docs-approved: <reason>` trailer, so `git log --grep Docs-approved` lists every
  approved change. Any other change to a finished document goes to a reviewer model, which passes
  it only if it adds (detail left open, new IDs, progress, clarifications that keep the meaning)
  without weakening anything; the user can approve what it stops, too. Only the user approves:
  coding agents are told so, and denied the command where they allow it (`docs/agent-setup.md`).
- **On merge:** a merge into a phase branch or `main` is checked against the vision and that phase's
  documents: whether the change violates a requirement or contradicts the design, and whether the
  documents contradict each other. Merges that only bring a branch up to date (`main` into a phase,
  a phase into a feature) aren't checked. `make hooks` turns off fast-forward merges, which would
  skip the check.

Every check's prompt and answer is kept in `.git/doc-review/`, for measuring how well the checks
work. A problem stops the commit or merge, and so does a model that can't be reached. Fix the problem, or
skip the check with `--no-verify` if you're sure. The phase is read from the branch name, so phase
names have no `-` in them. Merges made outside git on this machine, such as on GitHub, aren't
checked.

The model is called through [llm](https://llm.datasette.io), installed into `.venv` by `make venv`,
which reaches OpenAI, Anthropic, Gemini, local models and more through plugins, so the checks don't
depend on one provider. Add the provider's plugin with `uv add --dev llm-<provider>` and store its
key in the system keyring with `make llm-key` (without a keyring: `.venv/bin/llm keys set
<provider>`, which keeps it in plain text). The models are settings, in `settings.yaml` under
`doc_checks`: `check_model` for the document checks and `review_model` for the one reviewing
changes to them; null, they use llm's default model. To pick your own without editing
`settings.yaml`, set `SETTINGS_DOC_CHECKS__CHECK_MODEL` or `SETTINGS_DOC_CHECKS__REVIEW_MODEL`, e.g.
in your shell profile. The reviewer works best on a different model, or provider, from the coding
agent's, so it doesn't share its blind spots. `doc_checks.llm_command` uses any other command
that reads a prompt on stdin and prints the answer instead. The docstring of
`scripts/git-hooks/llm.py` has the details.

## Project-specific rules

None yet.
