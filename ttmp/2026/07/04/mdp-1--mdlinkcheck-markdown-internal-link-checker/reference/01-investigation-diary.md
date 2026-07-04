---
Title: "Investigation Diary"
Ticket: mdp-1
Status: active
Topics:
    - python
    - cli
    - markdown
    - link-checker
    - stdlib-tool
DocType: reference
Intent: long-term
Owners: []
RelatedFiles:
    - Path: ttmp/2026/07/04/mdp-1--mdlinkcheck-markdown-internal-link-checker/design-doc/01-implementation-guide-for-new-interns.md
      Note: Comprehensive implementation guide
ExternalSources: []
Summary: >
  Chronological record of spec analysis, design doc creation, and reMarkable upload
  for the mdlinkcheck markdown link checker tool.
LastUpdated: 2026-07-04T17:01:00Z
---



# Diary

## Goal

Chronological record of the research, analysis, and design work for **mdlinkcheck** — a Python CLI tool that validates internal Markdown links. This diary documents the investigation into the frozen spec (`TASK.md.txt`) and acceptance tests (`test_acceptance.py`), and the creation of the comprehensive implementation guide for new interns.

## Step 1: Spec Analysis & Ticket Setup

### Prompt Context

**User prompt (verbatim):**

```
/momdel

Create a new docmgr ticket to implement @TASK.md.txt .



Create  a detailed analysis / design / implementation guide that is for a new intern, explaining all the parts of the system needed to understand what it is, with prose paragraphs and bullet point sand
pseudocode and diagrams and api references and file references. It should be very clear and technical. Store in the ticket and the nupload to remarkable.



Keep a diary as you work and commit at appropriate intervals.
```

**Assistant interpretation:** The user wants me to create a docmgr ticket for implementing the mdlinkcheck tool described in TASK.md.txt, write a comprehensive implementation guide for interns, store it in the ticket, upload to reMarkable, and keep a diary.

**Inferred user intent:** The user needs a structured research/design deliverable that a new intern could use to implement the mdlinkcheck CLI tool from scratch, based on the frozen specification and acceptance tests.

### What I did
- Read `TASK.md.txt` — the frozen specification for mdlinkcheck (invocation contract, link types, slug algorithm, JSON schema, exit codes).
- Read `test_acceptance.py` — 26 acceptance tests that define the full behavioral contract.
- Read `.ttmp.yaml` and verified the docmgr workspace is initialized.
- Created ticket `mdp-1` via `docmgr ticket create-ticket`.
- Added a design doc: `01-implementation-guide-for-new-interns.md`.
- Added a reference doc: `01-investigation-diary.md`.

### Why
The docmgr workspace needed to be initialized with a ticket and documents before the comprehensive analysis could be written and tracked.

### What worked
- `docmgr ticket create-ticket` created the full ticket workspace with index.md, tasks.md, changelog.md.
- Both document types (design-doc, reference) were created successfully.

### What didn't work
- N/A — initial setup was clean.

### What I learned
- The frozen slug algorithm is very specific: strip non `[a-z0-9 -]` characters, then replace spaces with hyphens. This means `## FAQ & Help` → `faq--help` (consecutive spaces → consecutive hyphens).
- `--ignore` affects scanning only, not link targets: links pointing at ignored files are still validated.
- The acceptance test uses `MDLC_REPO` environment variable — it runs the tool as a subprocess from the repo root.

### What was tricky to build
- Mapping the 26 acceptance tests to specific implementation concerns required careful cross-referencing between the spec and tests. Several tests target edge cases not explicitly described in the spec prose (e.g., directory-as-target, nested fences with different delimiters).

### What warrants a second pair of eyes
- The handling of duplicate reference definition labels (first wins vs last wins) is not tested explicitly.
- The behavior of collapsed reference links (`[text]` where label equals text) is not tested.

### What should be done in the future
- Implement the actual `mdlinkcheck` Python package based on this design doc.
- Run the acceptance test suite against the implementation.

### Code review instructions
- Start with `test_acceptance.py` — it defines the full contract.
- Verify `slug_from_heading()` against the frozen 4-step algorithm.
- Verify `split_out_fenced_blocks()` handles ``` and ~~~ fences with language identifiers.

### Technical details
- Ticket: `mdp-1`
- Ticket path: `2026/07/04/mdp-1--mdlinkcheck-markdown-internal-link-checker`
- Design doc: `design-doc/01-implementation-guide-for-new-interns.md`
- Diary: `reference/01-investigation-diary.md`

## Step 2: Upload to reMarkable

### What I did
- Ran `remarquee status` — confirmed OK.
- Ran `remarquee cloud account --non-interactive` — confirmed account `wesen@ruinwesen.com`.
- Ran dry-run bundle upload — verified PDF would be created with ToC.
- Ran actual bundle upload of design doc + diary — uploaded successfully.
- Verified remote listing at `/ai/2026/07/04/mdp-1`.

### Upload path
`/ai/2026/07/04/mdp-1` → `mdp-1 — mdlinkcheck Implementation Guide.pdf`

### What worked
- `remarquee upload bundle` created a single PDF with clickable ToC and uploaded to reMarkable cloud.

### Technical details
- Bundle: design-doc/01-implementation-guide-for-new-interns.md + reference/01-investigation-diary.md
- Pandoc was used for PDF rendering (LaTeX backend)
- PDF uploaded via rmapi to reMarkable cloud
