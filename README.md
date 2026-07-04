# mdlinkcheck

A Python command-line tool that validates internal links in a directory of Markdown files. Pure standard library only — no third-party runtime dependencies. Python 3.11+.

## Installation

No installation needed. Clone or copy the `mdlinkcheck/` package into your project.

## Usage

```bash
python -m mdlinkcheck <directory> [--json] [--ignore GLOB]...
```

### Arguments

- **`<directory>`** (required): Root directory to scan recursively for `*.md` files.
- **`--json`**: Emit machine-readable JSON report to stdout instead of human-readable text.
- **`--ignore GLOB`**: fnmatch-style glob matched against file's path relative to `<directory>` (forward slashes). Files matching the pattern are not scanned. May be repeated. Links pointing at ignored files are still validated normally.

### Exit Codes

| Code | Meaning |
|---|---|
| `0` | Scan completed, no broken links. |
| `1` | Scan completed, one or more broken links found. |
| `2` | Usage error (missing/nonexistent directory, unknown flag). |

## What is checked

### Inline links

- `[text](target)` — regular links
- `![alt](target)` — image links (checked the same way)

### Reference-style links

- `[text][label]` with `[label]: target` definitions (labels match case-insensitively)

### What is NOT checked

- Links inside fenced code blocks (``` or ~~~ fences) are completely ignored.
- External links (starting with `http:`, `https:`, or `mailto:`) are counted as skipped but never validated over the network.

### Link targets

| Target | Behavior |
|---|---|
| `docs/other.md` | Resolved relative to the containing file's directory. File or directory must exist. |
| `../img/pic.png` | Parent-relative paths work correctly. |
| `#section` | Anchor must exist in the same file. |
| `other.md#section` | File must exist AND anchor must exist in that file. |

### Anchor algorithm (GitHub-compatible)

Anchors are generated from ATX headings (`#` through `######`) using this exact algorithm:

1. Strip leading/trailing whitespace from heading text.
2. Lowercase.
3. Remove every character that is not a lowercase letter, digit, space, or hyphen.
4. Replace each space with a hyphen (consecutive spaces → consecutive hyphens).

Example: `## FAQ & Help` → slug `faq--help`

## JSON report format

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

- `links_checked`: links that were actually validated (broken or not).
- `links_skipped`: external links that were skipped.
- `broken`: sorted by (`file`, `line`) ascending.

## Module structure

```
mdlinkcheck/
    __init__.py      # Package marker
    __main__.py      # CLI entry point, orchestration
    parse.py         # Markdown parsing (fences, links, headings)
    resolve.py       # Slug algorithm, link classification, path resolution
    report.py        # JSON + human-readable report output
```

## License

No license specified — use freely for internal purposes.
