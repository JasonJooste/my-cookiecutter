# Software Requirements Specification
## For Photo Archive — Vision

Status: MVP in progress. REQ-FUNC-001 and REQ-FUNC-002 done; REQ-FUNC-003 remains.

## 1. Introduction

### 1.3 Definitions
- **Photo:** any JPEG, PNG or HEIC file under `data/raw/photos/`, including those in subdirectories.
- **Taken date:** the EXIF DateTimeOriginal of a photo, in the camera's local time.
- **Duplicate:** two photos whose pixel content is identical, whatever their names or metadata.

## 2. Overall Description

### 2.3 Product Constraints
- Every output must be reproducible from `data/raw/` alone: no step may depend on files fetched by hand.
- The original photos are never modified, moved or deleted.
- The pipeline must run on a laptop with 8 GB of RAM.

### 2.6 Apportioning of Requirements
| ID | Phase |
|----|-------|
| REQ-FUNC-001 | MVP |
| REQ-FUNC-002 | MVP |
| REQ-FUNC-003 | MVP |
| REQ-PERF-001 | P2 |

## 3. Requirements

- ID: REQ-FUNC-001
- Title: Index every photo
- Statement: The system shall list every photo with its path, size and taken date.
- Acceptance Criteria: Every photo appears exactly once; a photo without a taken date has an empty date, not a guessed one.
- Verification Method: Test

- ID: REQ-FUNC-002
- Title: Find duplicates
- Statement: The system shall report every group of duplicates.
- Acceptance Criteria: Every pair of duplicates is in the same group; no group holds two photos that differ.
- Verification Method: Test

- ID: REQ-FUNC-003
- Title: Export by year
- Statement: The system shall export a CSV per year of the photos taken that year.
- Acceptance Criteria: Each photo with a taken date is in exactly one year's CSV.
- Verification Method: Test

- ID: REQ-PERF-001
- Title: Indexing speed
- Statement: The system shall index 100,000 photos in under 30 minutes on the reference laptop.
- Acceptance Criteria: Measured on the reference set, three runs, the slowest under 30 minutes.
- Verification Method: Analysis

## 4. Verification
| Requirement ID | Verification Method | Test/Artifact Link | Status |
|----------------|---------------------|--------------------|--------|
| REQ-FUNC-001 | Test | tests/test_index.py | passed |
| REQ-FUNC-002 | Test | tests/test_duplicates.py | passed |

## Appendix A. Open questions
- ❓ OPEN-001: should videos count as photos?
