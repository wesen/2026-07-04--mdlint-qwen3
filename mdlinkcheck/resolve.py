"""Link classification, slug generation, and file/anchor resolution.

This module handles:
- Generating URL-safe slugs from ATX heading text (frozen algorithm).
- Classifying links as external, empty, or internal.
- Resolving relative file paths from containing file's directory.
- Validating anchor presence in target files.
"""

import os
import re
from pathlib import Path


# External URL schemes — these are never checked over the network
EXTERNAL_SCHEMES = ('http:', 'https:', 'mailto:')


def slug_from_heading(heading_text: str) -> str:
    """Generate a URL slug from ATX heading text.

    Frozen 4-step algorithm (GitHub-compatible subset):
    1. Strip leading/trailing whitespace.
    2. Lowercase.
    3. Remove every character that is not a lowercase letter, digit, space, or hyphen.
    4. Replace each space with a hyphen (consecutive spaces → consecutive hyphens).

    Args:
        heading_text: The raw text content of an ATX heading (after # marks).

    Returns:
        A URL-safe slug string.

    Examples:
        >>> slug_from_heading("FAQ & Help")
        'faq--help'
        >>> slug_from_heading("Hello World")
        'hello-world'
        >>> slug_from_heading("C++ Programming")
        'c--programming'
    """
    text = heading_text.strip().lower()
    text = re.sub(r'[^a-z0-9 -]', '', text)  # step 3: remove non-alphanumeric/hyphen/space
    text = text.replace(' ', '-')             # step 4: spaces to hyphens
    return text


def classify_link(target: str) -> str:
    """Classify a link target as 'external', 'empty', or 'internal'.

    Args:
        target: The raw link target string (from inside [text](target)).

    Returns:
        One of 'external', 'empty', or 'internal'.
    """
    if target == '':
        return 'empty'
    for scheme in EXTERNAL_SCHEMES:
        if target.startswith(scheme):
            return 'external'
    return 'internal'


def split_file_and_anchor(target: str) -> tuple:
    """Split a link target into file part and anchor part.

    Args:
        target: A link target string, possibly containing #fragment.

    Returns:
        Tuple of (file_part, anchor_part).
        file_part is empty string if anchor-only link (e.g., "#section").
        anchor_part is None if no anchor present.
    """
    if '#' in target:
        file_part, anchor_part = target.split('#', 1)
    else:
        file_part = target
        anchor_part = None
    return file_part, anchor_part


def resolve_target_path(
    target: str,
    containing_dir: Path,
    scan_root: Path,
) -> tuple:
    """Resolve a link target to an absolute path.

    Relative paths are resolved from the containing file's directory,
    NOT from the scan root.

    Args:
        target: The link target (may include #anchor).
        containing_dir: Directory of the file containing this link.
        scan_root: The root directory being scanned.

    Returns:
        Tuple of (resolved_path, anchor_part).
        resolved_path is None if the target is anchor-only (#section).
    """
    file_part, anchor_part = split_file_and_anchor(target)

    if file_part == '':
        # Anchor-only link: resolves to the same file
        return None, anchor_part

    # Resolve relative to containing file's directory
    resolved = containing_dir / file_part
    resolved = Path(os.path.normpath(resolved))
    return resolved, anchor_part


def load_target_anchors(target_path: Path) -> set:
    """Load anchor slugs from a target Markdown file.

    Reads the file, splits out fenced blocks, and extracts ATX heading slugs.

    Args:
        target_path: Absolute path to the target Markdown file.

    Returns:
        Set of anchor slug strings.
    """
    from .parse import split_out_fenced_blocks, ATX_HEADING_RE

    text = target_path.read_text(encoding='utf-8')
    lines = text.splitlines()
    segments = split_out_fenced_blocks(lines)
    from .resolve import slug_from_heading

    anchors: set = set()
    for line_idx, line_text, in_fence in segments:
        if in_fence:
            continue
        m = ATX_HEADING_RE.match(line_text)
        if m:
            heading_text = m.group(2)
            slug = slug_from_heading(heading_text)
            anchors.add(slug)
    return anchors


def is_valid_target(resolved_path: Path) -> bool:
    """Check if a resolved path exists as either a file or directory.

    Args:
        resolved_path: The path to check.

    Returns:
        True if the path exists as file or directory.
    """
    return resolved_path.exists()
