---
status: accepted
date: 2026-11-02
---

# D-001: Compare photos by a hash of their decoded pixels

## Context and Problem Statement

REQ-FUNC-002 needs duplicates found by pixel content, whatever the file's metadata or name.

## Considered Options

* SHA-256 of the file's bytes
* SHA-256 of the decoded pixels
* A perceptual hash

## Decision Outcome

Chosen option: "SHA-256 of the decoded pixels", because it ignores metadata, as the definition of a duplicate requires, and never groups photos that differ, which a perceptual hash would.

### Consequences

* Good, because it meets REQ-FUNC-002 exactly.
* Bad, because decoding every photo is slower than hashing the bytes.
