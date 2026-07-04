"""mdlinkcheck — Markdown internal link checker.

Usage:
    python -m mdlinkcheck <directory> [--json] [--ignore GLOB]...

Exit codes:
    0 — no broken links
    1 — broken links found
    2 — usage error
"""

import argparse
import fnmatch
import os
import sys
from pathlib import Path

from .parse import (
    extract_anchors,
    extract_inline_links,
    extract_reference_definitions,
    extract_reference_links,
    split_out_fenced_blocks,
)
from .report import LinkIssue, ScanResult, to_human, to_json
from .resolve import (
    classify_link,
    is_valid_target,
    load_target_anchors,
    split_file_and_anchor,
)


def parse_args(argv=None):
    """Parse command-line arguments.

    Returns argparse.Namespace with:
        directory: str — path to scan
        json: bool — emit JSON output
        ignore: list[str] — glob patterns for files to skip
    """
    parser = argparse.ArgumentParser(
        prog='mdlinkcheck',
        description='Check internal links in Markdown files.',
    )
    parser.add_argument(
        'directory',
        help='Root directory to scan recursively for .md files',
    )
    parser.add_argument(
        '--json',
        action='store_true',
        default=False,
        help='Emit machine-readable JSON report',
    )
    parser.add_argument(
        '--ignore',
        action='append',
        default=[],
        metavar='GLOB',
        help='fnmatch glob pattern — files matching are not scanned '
             '(may be repeated)',
    )
    return parser.parse_args(argv)


def scan_file(
    file_path: Path,
    file_rel: Path,
    anchors: dict,
    ref_defs: dict,
    scan_root: Path,
) -> tuple:
    """Scan a single Markdown file for links and validate them.

    Args:
        file_path: Absolute path to the Markdown file.
        file_rel: Relative path (forward slashes) for reporting.
        anchors: Anchors from the same file (for #anchor links).
        ref_defs: Reference definitions from the same file.
        scan_root: Root scan directory.

    Returns:
        Tuple of (issues: list[LinkIssue], checked: int, skipped: int).
    """
    issues: list = []
    checked = 0
    skipped = 0

    text = file_path.read_text(encoding='utf-8')
    lines = text.splitlines()
    segments = split_out_fenced_blocks(lines)

    # Extract inline and image links
    links = extract_inline_links(segments)
    for line_idx, target, is_image in links:
        classification = classify_link(target)

        if classification == 'empty':
            line_no = line_idx + 1  # 1-indexed
            issues.append(LinkIssue(
                file_rel.as_posix(), line_no, target, 'empty-target',
            ))
            checked += 1
        elif classification == 'external':
            skipped += 1
        else:
            # Internal link — resolve and validate
            _validate_internal_link(
                target, file_rel, line_idx, anchors, ref_defs,
                scan_root, issues,
            )
            checked += 1

    # Extract reference-style links
    ref_links = extract_reference_links(segments)
    for line_idx, label in ref_links:
        label_lower = label.lower()
        line_no = line_idx + 1

        if label_lower not in ref_defs:
            issues.append(LinkIssue(
                file_rel.as_posix(), line_no, label, 'undefined-reference',
            ))
            checked += 1
        else:
            target = ref_defs[label_lower]
            # Validate the reference target as an internal link
            _validate_internal_link(
                target, file_rel, line_idx, anchors, ref_defs,
                scan_root, issues,
            )
            checked += 1

    return issues, checked, skipped


def _validate_internal_link(
    target: str,
    file_rel: Path,
    line_idx: int,
    anchors: dict,
    ref_defs: dict,
    scan_root: Path,
    issues: list,
) -> None:
    """Validate an internal link target, appending issues as needed.

    Does NOT modify checked count — the caller handles that.
    """
    line_no = line_idx + 1  # 1-indexed

    file_part, anchor_part = split_file_and_anchor(target)

    if file_part == '':
        # Anchor-only link — resolve against same file
        if anchor_part and anchor_part not in anchors:
            issues.append(LinkIssue(
                file_rel.as_posix(), line_no, target, 'missing-anchor',
            ))
    else:
        # File + optional anchor — resolve relative to containing file
        containing_dir = (scan_root / file_rel).parent
        resolved = containing_dir / file_part
        resolved = Path(os.path.normpath(resolved))

        if not is_valid_target(resolved):
            issues.append(LinkIssue(
                file_rel.as_posix(), line_no, target, 'missing-file',
            ))
        else:
            # File exists — check anchor if present
            if anchor_part:
                # Need to load anchors from target file
                target_anchors = load_target_anchors(resolved)
                if anchor_part not in target_anchors:
                    issues.append(LinkIssue(
                        file_rel.as_posix(), line_no, target, 'missing-anchor',
                    ))


def run(directory: Path, ignore_globs: list[str], json_output: bool) -> int:
    """Run the full link-checking scan.

    Args:
        directory: Root directory to scan.
        ignore_globs: List of fnmatch glob patterns.
        json_output: If True, emit JSON; otherwise human-readable.

    Returns:
        Exit code: 0 (clean), 1 (broken), 2 (usage error).
    """
    # Collect all .md files
    all_files = sorted(
        p.relative_to(directory)
        for p in directory.rglob('*.md')
        if p.is_file()
    )

    # Filter by ignore patterns
    scan_files = []
    for f in all_files:
        rel_path_str = f.as_posix()
        if not any(fnmatch.fnmatch(rel_path_str, g) for g in ignore_globs):
            scan_files.append(f)

    # Per-file scan
    all_issues: list = []
    total_checked = 0
    total_skipped = 0

    for rel_path in scan_files:
        file_path = directory / rel_path

        # Parse file
        text = file_path.read_text(encoding='utf-8')
        lines = text.splitlines()
        segments = split_out_fenced_blocks(lines)

        # Extract anchors and reference definitions from this file
        file_anchors = set()
        for line_idx, line_text, in_fence in segments:
            if in_fence:
                continue
            from .parse import ATX_HEADING_RE
            from .resolve import slug_from_heading
            m = ATX_HEADING_RE.match(line_text)
            if m:
                heading_text = m.group(2)
                slug = slug_from_heading(heading_text)
                file_anchors.add(slug)

        ref_defs = extract_reference_definitions(segments)

        # Build local anchors dict for quick lookup
        anchors_dict = {a: True for a in file_anchors}

        # Scan links
        issues, checked, skipped = scan_file(
            file_path, rel_path, anchors_dict, ref_defs, directory,
        )
        all_issues.extend(issues)
        total_checked += checked
        total_skipped += skipped

    # Build report
    result = ScanResult(
        files_scanned=len(scan_files),
        links_checked=total_checked,
        links_skipped=total_skipped,
        broken=all_issues,
    )

    # Output
    if json_output:
        print(to_json(result))
    else:
        print(to_human(result))

    return 1 if result.broken else 0


def main(argv=None) -> int:
    """Entry point for `python -m mdlinkcheck`.

    Parses arguments, validates input, and runs the scan.
    Returns an exit code (0, 1, or 2).
    """
    args = parse_args(argv)

    directory = Path(args.directory)

    # Validate directory
    if not directory.exists():
        print(f"Error: '{args.directory}' does not exist", file=sys.stderr)
        return 2
    if not directory.is_dir():
        print(f"Error: '{args.directory}' is not a directory", file=sys.stderr)
        return 2

    return run(directory, args.ignore, args.json)


if __name__ == '__main__':
    sys.exit(main())
