---
Title: "Implementation Guide for mdlinkcheck — Markdown Internal Link Checker"
Ticket: mdp-1
Status: active
Topics:
    - python
    - cli
    - markdown
    - link-checker
    - stdlib-tool
DocType: design-doc
Intent: long-term
Owners: []
RelatedFiles:
    - Path: /home/manuel/code/wesen/2026-07-04--mdlint-qwen3/TASK.md.txt
      Note: Frozen specification (invocation contract, exit codes, link types, slug algorithm, JSON schema)
    - Path: /home/manuel/code/wesen/2026-07-04--mdlint-qwen3/test_acceptance.py
      Note: Frozen acceptance test suite (26 tests defining behavioral contract)
ExternalSources: []
Summary: >
  Comprehensive implementation guide for a new intern to understand and implement mdlinkcheck.
  Covers architecture, frozen slug algorithm, link classification, fenced-block exclusion,
  ignore-glob semantics, JSON/human output, test strategy, phased implementation plan,
  API references, decision records, ASCII diagrams, and pseudocode.
LastUpdated: 2026-07-04T17:01:00Z
---



# Implementation Guide: mdlinkcheck

## Executive Summary

**mdlinkcheck** is a Python 3.11+ command-line tool that validates **internal** links inside a directory tree of Markdown files. It is a **pure standard-library** tool — no third-party runtime dependencies. The tool:

- Recursively finds all `*.md` files in a given directory.
- Parses each file for inline links (`[text](target)`) and reference-style links (`[text][label]` / `[label]: target`).
- Skips links inside fenced code blocks (``` or ~~~).
- Classifies links as external (skipped) or internal (checked).
- Resolves relative paths from the **containing file's directory**.
- Validates anchors against ATX headings using a **frozen slug algorithm**.
- Produces either a human-readable report or a machine-readable JSON report (`--json`).

This guide is written for a new intern who needs to understand every part of the system, from the frozen spec to the acceptance tests, with concrete code, pseudocode, and file references.

---

## 1. Problem Statement and Scope

### The Problem

Markdown projects accumulate dead links over time:

- Moved files → broken relative links.
- Renamed headings → broken anchor links.
- Reference definitions forgotten → undefined reference links.

A CLI tool that catches these issues **locally** (no network calls) is valuable for CI pipelines and pre-commit hooks.

### Scope

- **In scope**: Internal file links, anchor links, reference-style links, fenced-code-block exclusion, `--ignore` glob patterns, JSON + human-readable output.
- **Out of scope**: Network HTTP checks for external URLs, inline code-span exclusion (implementer's choice), HTML link parsing, GFM autolinks.

---

## 2. Frozen Invocation Contract

### Command

```
python -m mdlinkcheck <directory> [--json] [--ignore GLOB]...
```

### Arguments

| Argument | Behavior |
|---|---|
| `<directory>` | Root to scan recursively. Must exist and be a directory. |
| `--json` | Emit JSON report to stdout instead of human-readable text. |
| `--ignore GLOB` | fnmatch-style glob matched against file's path **relative** to `<directory>` (forward slashes). Matching files are **not scanned**. Links **pointing at** ignored files are still validated. |

### Exit Codes (FROZEN — never change)

| Code | Meaning |
|---|---|
| `0` | Scan completed, no broken links. |
| `1` | Scan completed, one or more broken links found. |
| `2` | Usage error (missing directory, nonexistent path, unknown flag). |

### Module Entry Point

The tool is invoked as a module. This means you need:

```
mdlinkcheck/
    __init__.py
    __main__.py    ← entry point; calls the CLI main()
    parse.py       ← Markdown parsing (fenced blocks, link extraction)
    resolve.py     ← link classification, anchor slug, path resolution
    report.py      ← JSON + human-readable report output
```

The `__main__.py` file is responsible for:
1. Parsing `sys.argv`.
2. Validating the `<directory>` argument.
3. Calling the scan logic.
4. Printing the report.
5. Exiting with the correct code.

---

## 3. Architecture Overview

```
┌─────────────────────────────────────────────────┐
│                  __main__.py                     │
│         (CLI parsing → orchestrate)              │
└────────────────┬────────────────────────────────┘
                 │
        ┌────────▼────────┐
        │   scan()        │  ← recursive directory walk
        │                 │  ← per-file dispatch
        │                 │  ← ignore-glob filtering
        └────────┬────────┘
                 │
    ┌────────────┼────────────┐
    │            │            │
┌───▼───┐  ┌───▼────┐  ┌───▼──────┐
│parse. │  │resolve.│  │ report.  │
│  py   │  │  py    │  │   py     │
│       │  │        │  │          │
│fence  │  │classify│  │ JSON     │
│exclude│  │links   │  │ human    │
│link   │  │resolve │  │ text     │
│extract│  │anchors │  │ output   │
│inline │  │files   │  │          │
│refs   │  └────────┘  └──────────┘
└───────┘
```

---

## 4. Module 1: Markdown Parsing (`parse.py`)

This module handles two responsibilities:

### 4.1 Fenced-Code-Block Exclusion

Fenced code blocks can use either ` ``` ` or `~~~` as delimiters. Everything between an opening fence and its matching closing fence must be **completely ignored** — no links extracted, no anchors generated.

```python
def split_out_fenced_blocks(lines: list[str]) -> list[tuple[int, str, bool]]:
    """Split lines into segments with fenced code blocks excluded.

    Returns a list of (line_index_0_based, line_text, in_fence) tuples,
    where in_fence is True if the line is inside a fenced code block.
    """
```

**Fence detection algorithm:**

1. Iterate through lines.
2. A line starting with 3+ backticks (```), optionally followed by a language identifier (e.g., ` ```markdown`), starts a fence.
3. A line consisting of only 3+ matching fence characters (same delimiter) ends the fence.
4. Same for `~~~`.

**Edge case to handle:** Nested fences with different delimiters are valid Markdown. ``` inside ~~~ is not a closing fence.

### 4.2 Inline Link Extraction

Two inline patterns:

- **Regular links**: `[text](target)`
- **Image links**: `![alt](target)` (same structure, but preceded by `!`)

The raw link target is everything inside the parentheses. The `!` prefix is detected but does not change validation — images are checked the same way as links.

```python
import re

INLINE_LINK_RE = re.compile(r'(?<!!)(\[.+?\])\(([^)]*)\)')       # regular link
IMAGE_LINK_RE  = re.compile(r'(!\[.+?\])\(([^)]*)\)')             # image link
```

### 4.3 Reference-Style Link Extraction

Reference links have two components:

1. **Definition** (on its own line): `[label]: target`
2. **Usage**: `[text][label]` (full form) or `[text]` (collapsed form — label equals text)

```python
REFERENCE_DEF_RE = re.compile(r'^\s{0,3}\[([^\]]+)\]:\s+(.+)$')
REFERENCE_LINK_RE = re.compile(r'\[([^\]]+)\]\[([^\]]+)\]')
```

**Important:** Labels match **case-insensitively**. So `[RefLabel]` and `[reflabel]` are the same definition.

### 4.4 Anchor Extraction (from ATX Headings)

Anchors are generated from **ATX headings only** (lines starting with `#` through `######`).

```python
ATX_HEADING_RE = re.compile(r'^(#{1,6})\s+(.*?)(?:\s+#+\s*)?$')
```

Only headings **outside** fenced code blocks produce anchors.

---

## 5. Frozen Slug Algorithm (Decision Record)

### Decision: Anchor Slug Generation

- **Context:** The spec freezes the exact algorithm for generating URL fragments from ATX heading text. This must be GitHub-compatible (subset).
- **Options considered:**
    1. Use the frozen algorithm (character-by-character filter).
    2. Use a library like `markdown` or `markdown-it-py`. → Rejected: no third-party deps.
    3. Use `re.sub` for each step. → Equivalent to option 1, cleaner code.
- **Decision:** Implement the 4-step algorithm exactly as specified, using `re.sub` for filtering.
- **Rationale:** The spec is frozen. The algorithm is deterministic and simple.
- **Consequences:** No duplicate-heading numbering is required. Anchor matching is exact slug comparison.

### The Frozen Algorithm (verbatim from spec)

```python
def slug_from_heading(heading_text: str) -> str:
    """Generate a URL slug from ATX heading text.
    
    Steps (frozen from spec):
    1. Strip leading/trailing whitespace.
    2. Lowercase.
    3. Remove every character that is not a lowercase letter, digit, space, or hyphen.
    4. Replace each space with a hyphen (consecutive spaces → consecutive hyphens).
    """
    text = heading_text.strip().lower()
    text = re.sub(r'[^a-z0-9 -]', '', text)    # step 3
    text = text.replace(' ', '-')               # step 4
    return text
```

**Example trace:**
```
Heading:  "## FAQ & Help"
Step 1:   "FAQ & Help"
Step 2:   "faq & help"
Step 3:   "faq  help"      (removed '&', kept spaces)
Step 4:   "faq--help"      (spaces → hyphens)
Result:   "faq--help"
```

**Test evidence** (from `test_acceptance.py` line `test_cross_file_anchor_slug_punctuation`):
```python
# "## FAQ & Help" -> slug "faq--help" per the frozen algorithm.
write(tmp_path, "a.md", "[faq](b.md#faq--help)\n[bad](b.md#faq-help)\n")
write(tmp_path, "b.md", "## FAQ & Help\n")
# → "faq--help" resolves (valid anchor)
# → "faq-help" is missing-anchor (wrong slug)
```

---

## 6. Module 2: Link Classification & Resolution (`resolve.py`)

### 6.1 Link Classification

For each link target discovered in a file, classify it:

```python
EXTERNAL_SCHEMES = ('http:', 'https:', 'mailto:')

def classify_link(target: str) -> str:
    """Return 'external', 'empty', or 'internal'."""
    if target == '':
        return 'empty'
    for scheme in EXTERNAL_SCHEMES:
        if target.startswith(scheme):
            return 'external'
    return 'internal'
```

### 6.2 Internal Link Resolution

Internal links can be:

| Target pattern | Meaning |
|---|---|
| `docs/other.md` | File path relative to containing file's directory |
| `../img/pic.png` | Path with `..` components |
| `#section` | Anchor only — must exist in the **same** file |
| `other.md#section` | File + anchor |
| `docs/#section` | Directory target with anchor (directory is valid) |

**Resolution algorithm:**

1. Split target into `file_part` and `anchor_part` on first `#`.
2. If `file_part` is empty → anchor-only link (same file).
3. Otherwise, resolve `file_part` relative to the **containing file's directory** using `os.path.normpath()`.
4. If file does not exist → reason: `missing-file`.
5. If file exists and has an anchor:
    - Load headings from the target file.
    - Generate slugs for all headings (same fence exclusion).
    - If anchor slug not found → reason: `missing-anchor`.

**Directory targets are valid:** A link to a directory (e.g., `[dir](docs)`) is not broken. Only `file` must exist as file OR directory.

### 6.3 Reference Link Resolution

For `[text][label]`:

1. Look up `label` (case-insensitive) in the file's reference definitions.
2. If not found → reason: `undefined-reference`.
3. If found, resolve the target as an internal link (file + optional anchor).

### 6.4 Data Structures

```python
@dataclass
class LinkIssue:
    file: str        # relative to scan root, forward slashes
    line: int        # 1-indexed
    target: str      # raw target as written
    reason: str      # missing-file | missing-anchor | undefined-reference | empty-target

@dataclass
class ScanResult:
    files_scanned: int
    links_checked: int
    links_skipped: int
    broken: list[LinkIssue]  # sorted by (file, line) ascending
```

---

## 7. Module 3: Report Output (`report.py`)

### 7.1 JSON Report (Frozen Schema)

```json
{
  "files_scanned": 5,
  "links_checked": 12,
  "links_skipped": 3,
  "broken": [
    {
      "file": "a.md",
      "line": 4,
      "target": "missing.md",
      "reason": "missing-file"
    }
  ]
}
```

- `links_checked`: counts links that were actually validated (broken or not). External links are NOT counted here.
- `broken`: sorted by (`file`, `line`) ascending.

### 7.2 Human-Readable Output

Format is **implementer's choice**, but the test verifies:
- The target filename appears somewhere in the stdout when there are broken links.
- Exit code is `1`.

Example:
```
Link check complete: 5 files scanned, 12 links checked, 3 skipped, 1 broken

✗ a.md:4  [missing.md] → missing-file
```

---

## 8. Main Orchestration Flow (`__main__.py`)

```python
def main(argv: list[str] | None = None) -> int:
    # 1. Parse arguments
    args = parse_args(argv)  # exit 2 on unknown flags, missing dir
    
    directory = Path(args.directory)
    if not directory.is_dir():
        print(f"Error: {directory} is not a directory", file=sys.stderr)
        return 2
    
    # 2. Collect ignore patterns
    ignore_globs = list(args.ignore)  # may be empty
    
    # 3. Walk directory for .md files
    all_files = sorted(
        p.relative_to(directory)
        for p in directory.rglob('*.md')
        if p.is_file()
    )
    
    # 4. Filter by ignore globs
    scan_files = [
        f for f in all_files
        if not any(fnmatch(f.as_posix(), g) for g in ignore_globs)
    ]
    
    # 5. Parse each file, collect links and issues
    results = []
    links_checked = 0
    links_skipped = 0
    
    for rel_path in scan_files:
        file_path = directory / rel_path
        file_text = file_path.read_text(encoding='utf-8').splitlines()
        
        # Split out fenced blocks → get only inline lines
        segments = split_out_fenced_blocks(file_text)
        inline_lines = [(idx, text) for idx, text, in_fence in segments if not in_fence]
        
        # Extract anchors (from headings only)
        anchors = {}
        for line_idx, line_text in inline_lines:
            m = ATX_HEADING_RE.match(line_text)
            if m:
                heading_text = m.group(2)
                slug = slug_from_heading(heading_text)
                anchors[slug] = True
        
        # Extract reference definitions
        ref_defs = {}
        for line_idx, line_text in inline_lines:
            m = REFERENCE_DEF_RE.match(line_text)
            if m:
                label = m.group(1).lower()
                target = m.group(2).strip()
                ref_defs[label] = target
        
        # Extract links from inline lines
        issues = []
        for line_idx, line_text in inline_lines:
            line_no = line_idx + 1  # 1-indexed
            
            for m in IMAGE_LINK_RE.finditer(line_text):
                target = m.group(2)
                issue = validate_link(target, rel_path, line_no, anchors, ref_defs, directory)
                if issue:
                    issues.append(issue)
            
            for m in INLINE_LINK_RE.finditer(line_text):
                target = m.group(2)
                issue = validate_link(target, rel_path, line_no, anchors, ref_defs, directory)
                if issue:
                    issues.append(issue)
            
            # Check reference-style links
            for m in REFERENCE_LINK_RE.finditer(line_text):
                label = m.group(2).lower()
                if label not in ref_defs:
                    issues.append(LinkIssue(rel_path.as_posix(), line_no,
                                           m.group(0), 'undefined-reference'))
                    links_checked += 1
                else:
                    target = ref_defs[label]
                    issue = validate_link(target, rel_path, line_no, anchors, ref_defs, directory)
                    if issue:
                        issues.append(issue)
                    links_checked += 1
        
        results.append((rel_path, issues))
    
    # 6. Compile report
    all_broken = []
    for rel_path, issues in results:
        all_broken.extend(issues)
    
    all_broken.sort(key=lambda x: (x.file, x.line))
    
    report = ScanResult(
        files_scanned=len(scan_files),
        links_checked=links_checked,
        links_skipped=links_skipped,
        broken=all_broken
    )
    
    # 7. Output
    if args.json:
        print(json.dumps(report_to_dict(report), indent=2))
    else:
        print_human(report)
    
    # 8. Exit
    return 1 if report.broken else 0
```

### 8.1 The `validate_link` Helper

```python
def validate_link(target: str, file_rel: Path, line: int,
                  anchors: dict, ref_defs: dict,
                  scan_root: Path) -> LinkIssue | None:
    """Classify and validate a single link target.
    
    Returns a LinkIssue if the link is broken, None if valid.
    Also increments links_checked or links_skipped via side-effect
    (or better: return a tuple of (issue, count_type)).
    """
    # Empty target
    if target == '':
        return LinkIssue(file_rel.as_posix(), line, target, 'empty-target')
    
    # External
    for scheme in EXTERNAL_SCHEMES:
        if target.startswith(scheme):
            return None  # skipped
    
    # Split file and anchor
    if '#' in target:
        file_part, anchor_part = target.split('#', 1)
    else:
        file_part, anchor_part = target, None
    
    # Same-file anchor link
    if file_part == '':
        if anchor_part and anchor_part not in anchors:
            return LinkIssue(file_rel.as_posix(), line, target, 'missing-anchor')
        return None  # valid
    
    # Resolve file path relative to containing file's directory
    containing_dir = (scan_root / file_rel).parent
    resolved = containing_dir / file_part
    resolved = Path(os.path.normpath(resolved))
    
    # Check file/directory exists
    if not resolved.exists():
        return LinkIssue(file_rel.as_posix(), line, target, 'missing-file')
    
    # Check anchor if present
    if anchor_part:
        target_file_text = resolved.read_text(encoding='utf-8').splitlines()
        target_segments = split_out_fenced_blocks(target_file_text)
        target_anchors = {}
        for idx, text, _ in target_segments:
            m = ATX_HEADING_RE.match(text)
            if m:
                slug = slug_from_heading(m.group(2))
                target_anchors[slug] = True
        if anchor_part not in target_anchors:
            return LinkIssue(file_rel.as_posix(), line, target, 'missing-anchor')
    
    return None
```

---

## 9. Ignoring Files (`--ignore`)

The `--ignore` flag uses **fnmatch** against the file's **relative path** (forward slashes).

```python
import fnmatch

# Example: --ignore "drafts/*"
# "drafts/skip.md" → fnmatch("drafts/skip.md", "drafts/*") → True → SKIPPED
# "keep.md" → fnmatch("keep.md", "drafts/*") → False → scanned
```

**Critical behavior** (from `test_ignored_file_still_valid_as_target`):

- Ignored files are **not scanned** (their own links are not checked).
- But **links pointing at** ignored files are still valid targets and are checked normally.

```
a.md ─────→ drafts/skip.md   ← link in a.md IS checked (skip.md must exist)
drafts/skip.md ────→ nope.md ← link in skip.md is NOT checked (skip.md is ignored)
```

---

## 10. Test Strategy

### 10.1 Acceptance Test Suite

The file `test_acceptance.py` is **frozen** — it defines the contract. Run it against your repo with:

```bash
MDLC_REPO=/path/to/this/repo python -m pytest test_acceptance.py -v
```

### 10.2 Test Categories

| Test function | What it verifies |
|---|---|
| `test_clean_dir_exit_0` | Clean file → exit 0, empty broken list |
| `test_broken_relative_link_exit_1` | Missing file → exit 1, `missing-file` |
| `test_usage_error_exit_2` | Nonexistent directory → exit 2 |
| `test_valid_relative_link` | Existing file link → not broken |
| `test_parent_relative_link` | `../` paths resolve correctly |
| `test_link_resolved_from_containing_file_dir` | Relative to containing file, not scan root |
| `test_image_link_checked` | `![alt](target)` checked same as `[text](target)` |
| `test_directory_as_target_is_valid` | Link to directory is valid |
| `test_same_file_anchor_valid` | `#heading` → `#heading` in same file |
| `test_same_file_anchor_broken` | Wrong anchor → `missing-anchor` |
| `test_cross_file_anchor_slug_punctuation` | Punctuation in heading → slug transformation |
| `test_anchor_to_missing_file_is_missing_file` | `gone.md#section` → `missing-file` (not anchor) |
| `test_heading_in_fence_produces_no_anchor` | Headings in ``` don't produce anchors |
| `test_links_in_fenced_block_ignored` | ``` and ~~~ fenced blocks fully excluded |
| `test_external_links_skipped` | http/https/mailto counted as skipped, not checked |
| `test_empty_target_broken` | `[x]()` → `empty-target` |
| `test_reference_link_resolves` | `[text][label]` + `[label]: target` works |
| `test_reference_link_case_insensitive` | `[RefLabel]` matches `[reflabel]` |
| `test_undefined_reference` | No matching definition → `undefined-reference` |
| `test_reference_to_missing_file` | Reference target doesn't exist → `missing-file` |
| `test_ignore_glob_skips_scanning` | `--ignore` excludes files from scan |
| `test_ignored_file_still_valid_as_target` | Link into ignored file still valid |
| `test_broken_sorted_by_file_then_line` | Broken list sorted by (file, line) |
| `test_line_numbers_1_indexed` | Line numbers are 1-indexed |
| `test_json_schema_keys` | JSON has correct top-level and broken-item keys |
| `test_human_output_no_json_flag` | Human output includes target filename |

### 10.3 Recommended Additional Unit Tests

Write these before the acceptance tests pass:

1. **Slug algorithm**: Test `## FAQ & Help` → `faq--help`, `# Hello World` → `hello-world`, `## C++ Programming` → `c--programming`.
2. **Fence boundary**: Test link immediately before/after fence, nested fences, fenced code with language identifier.
3. **Reference definitions**: Test multiple definitions with same label (last wins? first wins? spec doesn't say — check tests).
4. **Path normalization**: Test `./docs/../docs/file.md` resolves correctly.
5. **Empty directory**: Test with no .md files → exit 0, empty broken.

---

## 11. Implementation Phases

### Phase 1: Scaffolding & CLI (≈1 hour)

1. Create `mdlinkcheck/__init__.py` (empty).
2. Create `mdlinkcheck/__main__.py` with argument parsing using `argparse`.
3. Implement `--json` and `--ignore` flag parsing.
4. Implement exit code 2 for missing directory.
5. **Test**: `python -m mdlinkcheck /nonexistent` → exit 2.

### Phase 2: Markdown Parsing (≈2 hours)

1. Implement `split_out_fenced_blocks()` in `parse.py`.
2. Implement inline link regex extraction.
3. Implement reference definition and reference link extraction.
4. Implement ATX heading extraction (fence-aware).
5. **Test**: Write unit tests for fenced block exclusion with ``` and ~~~.

### Phase 3: Slug Algorithm (≈30 min)

1. Implement `slug_from_heading()` exactly as frozen.
2. **Test**: Verify `## FAQ & Help` → `faq--help`.

### Phase 4: Link Resolution (≈2 hours)

1. Implement `classify_link()` for external/empty/internal.
2. Implement file resolution relative to containing file.
3. Implement anchor resolution (same-file and cross-file).
4. Handle `missing-file` vs `missing-anchor` precedence.
5. **Test**: `test_anchor_to_missing_file_is_missing_file` must pass first.

### Phase 5: Main Orchestration (≈1.5 hours)

1. Wire directory walk, ignore-glob filtering.
2. Per-file parse → link extract → validate → collect issues.
3. Sort broken list by (file, line).
4. **Test**: Run `test_broken_relative_link_exit_1` and `test_valid_relative_link`.

### Phase 6: Report Output (≈30 min)

1. Implement JSON serialization matching the frozen schema.
2. Implement human-readable output.
3. **Test**: `test_json_schema_keys`, `test_human_output_no_json_flag`.

### Phase 7: Acceptance Test Suite (≈2 hours)

1. Run the full `test_acceptance.py` suite.
2. Fix failures one by one.
3. Ensure all 26 tests pass.

### Phase 8: README (≈30 min)

1. Write `README.md` documenting usage, flags, exit codes, link types supported.

---

## 12. API References

### Public API Surface

Only one public entry point: the CLI module invocation.

```bash
python -m mdlinkcheck <directory> [--json] [--ignore GLOB]...
```

### Internal Module API

```python
# parse.py
def split_out_fenced_blocks(lines: list[str]) -> list[tuple[int, str, bool]]
def extract_links(lines_segments: list[tuple[int, str, bool]]) -> list[Link]
def extract_anchors(lines_segments: list[tuple[int, str, bool]]) -> dict[str, int]

# resolve.py
def slug_from_heading(heading_text: str) -> str
def classify_link(target: str) -> Literal['external', 'empty', 'internal']
def validate_link(target: str, file_rel: Path, line: int,
                  anchors: dict, ref_defs: dict, scan_root: Path) -> LinkIssue | None

# report.py
def to_json(report: ScanResult) -> str
def to_human(report: ScanResult) -> str
```

### Data Classes

```python
@dataclass
class LinkIssue:
    file: str        # relative path, forward slashes
    line: int        # 1-indexed line number
    target: str      # raw target string
    reason: str      # one of: missing-file, missing-anchor, undefined-reference, empty-target

@dataclass
class ScanResult:
    files_scanned: int
    links_checked: int
    links_skipped: int
    broken: list[LinkIssue]
```

---

## 13. Key File References

| File | Purpose | Lines of Interest |
|---|---|---|
| `TASK.md.txt` | Frozen specification | Whole file — read carefully |
| `test_acceptance.py` | Frozen acceptance test suite | 26 tests, each targets a specific behavior |
| `mdlinkcheck/__main__.py` | Entry point, CLI, orchestration | Arg parsing, directory walk, report dispatch |
| `mdlinkcheck/parse.py` | Fenced blocks, link extraction | `split_out_fenced_blocks`, regex patterns |
| `mdlinkcheck/resolve.py` | Link classification, slug, path resolution | `slug_from_heading`, `validate_link` |
| `mdlinkcheck/report.py` | JSON + human output | JSON schema serialization |
| `README.md` | User documentation | Usage, flags, exit codes |

---

## 14. Risks, Alternatives, and Open Questions

### Risks

1. **Fence parsing edge cases**: A line with ` ``` ` inside a backtick code span is not a fence. The spec says inline code-span handling is implementer's choice, so a simple line-by-line approach is acceptable.
2. **Reference definition ordering**: The spec doesn't specify whether the first or last definition wins for duplicate labels. The acceptance tests don't test this explicitly, so pick one (last wins is common) and be consistent.
3. **Path separators**: On Windows, `rglob` returns backslashes. The spec requires forward slashes in the report. Use `path.as_posix()` for output.
4. **Encoding**: Assume UTF-8 for all Markdown files. The spec doesn't mention other encodings.

### Alternatives Considered

1. **Use `re` for everything vs. a proper Markdown parser**: Chosen `re` because stdlib-only. A full parser (e.g., `markdown`) would handle edge cases but adds a dependency.
2. **BFS vs DFS for directory walk**: `rglob` handles this internally. Ordering doesn't matter for correctness since we sort the final broken list.
3. **Single-module vs multi-module**: Multi-module (parse/resolve/report) improves testability and readability, aligning with the spec's quality expectation for "separable" modules.

### Open Questions

1. Should `--ignore` support multiple patterns per flag (e.g., `--ignore "drafts/*,*.bak"`) or require `--ignore` per pattern? The spec says "may be given multiple times," so one pattern per `--ignore` flag.
2. Collapsed reference links (`[text]` where label = text) — the acceptance tests don't test them explicitly, but they're part of standard Markdown. Consider implementing.

---

## 15. Diagrams

### Link Validation Flow

```
  Link Target
       │
       ▼
  ┌──────────┐
  │  empty?  │──Yes──→ reason: "empty-target"
  └────┬─────┘
       │No
       ▼
  ┌────────────┐
  │  external? │──Yes──→ skip (links_skipped++)
  └────┬───────┘
       │No
       ▼
  ┌──────────────┐
  │  has #?      │
  └───┬───────┬──┘
  Yes │       │No
      ▼       ▼
  ┌─────┐  ┌──────────────┐
  │file │  │file: exists? │──No──→ "missing-file"
  │part │  └──┬───────────┘
  │empty│     │Yes
  └──┬──┘     ▼
  Yes│   ┌──────────────────────┐
     │No │  file: exists?       │
     ▼   └──┬───────────────────┘
  ┌─────┐   │No              │Yes
  │Same │   ▼                 ▼
  │file │ "missing-file"  ┌──────────┐
  │only │                 │has #?    │
  └──┬──┘                 └──┬───┬──┘
     │Yes                    │No  │Yes
     ▼                       ▼    ▼
  ┌──────────┐          ┌────────┐  ┌────────────┐
  │valid ✓   │          │done ✓  │  │anchor in   │
  └──────────┘          └────────┘  │file?       │
                                    └──┬────┬────┘
                                   Yes │    │No
                                       ▼    ▼
                                   ┌────┐ ┌────────────┐
                                   │done│ │"missing-   │
                                   │ ✓  │ │"anchor"    │
                                   └────┘ └────────────┘
```

### Fenced Block Detection

```
  Line 1: "# Heading"          → not in fence
  Line 2: ""                   → not in fence
  Line 3: "```markdown"        → OPENING FENCE
  Line 4: "[link](x.md)"       → IN FENCE (ignored!)
  Line 5: "```"                → CLOSING FENCE
  Line 6: "Back to content"    → not in fence
```

---

## 16. Pseudocode Summary

### Complete Scan Flow

```
FUNCTION scan(directory, ignore_globs, json_output):
    
    # Step 1: Collect files
    all_files = recursive_find(directory, "*.md")
    rel_files = [f.relative_to(directory) for f in all_files]
    rel_files.sort()
    
    # Step 2: Apply ignore filter
    scan_files = [f for f in rel_files
                  if not any(fnmatch(f.as_posix(), g) for g in ignore_globs)]
    
    # Step 3: Per-file scan
    broken_issues = []
    total_checked = 0
    total_skipped = 0
    
    FOR rel_path IN scan_files:
        file_text = read_lines(directory / rel_path)
        segments = exclude_fenced_blocks(file_text)
        
        # Extract anchors and references
        anchors = extract_atx_headings(segments)
        ref_defs = extract_reference_definitions(segments)
        
        # Extract and validate links
        FOR each segment (line_idx, text, is_in_fence):
            IF is_in_fence: continue
            
            FOR each inline link match in text:
                target = match.group(2)
                IF classify(target) == "external":
                    total_skipped++
                    continue
                issue = resolve(target, rel_path, line_idx, anchors, ref_defs, directory)
                IF issue: broken_issues.append(issue)
                ELSE: total_checked++
            
            FOR each reference link match in text:
                label = match.label.lower()
                IF label not in ref_defs:
                    broken_issues.append(undefined_reference(rel_path, line_idx))
                    total_checked++
                ELSE:
                    target = ref_defs[label]
                    issue = resolve(target, rel_path, line_idx, anchors, ref_defs, directory)
                    IF issue: broken_issues.append(issue)
                    ELSE: total_checked++
    
    # Step 4: Sort and report
    broken_issues.sort_by((file, line))
    report = {files_scanned, links_checked, links_skipped, broken: broken_issues}
    
    IF json_output:
        print JSON(report)
    ELSE:
        print human(report)
    
    RETURN 1 if broken_issues else 0
```

---

## 17. References

- `TASK.md.txt` — Frozen specification (invocation, exit codes, link types, slug algorithm, JSON schema).
- `test_acceptance.py` — Frozen acceptance test suite (26 tests defining the contract).
- Python 3.11+ `re` module — regex patterns used throughout.
- Python 3.11+ `pathlib.Path` — file resolution and directory walking.
- Python 3.11+ `fnmatch` — glob matching for `--ignore`.
- Python 3.11+ `argparse` — CLI argument parsing.
