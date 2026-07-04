"""Markdown parsing: fenced-block exclusion, link extraction, heading extraction.

This module handles:
- Splitting Markdown lines into segments with fenced code blocks excluded.
- Extracting inline links ([text](target)) and image links (![alt](target)).
- Extracting reference-style definitions ([label]: target) and usages ([text][label]).
- Extracting ATX headings (# Heading) for anchor generation.
"""

import re
from typing import Iterator, List, Tuple

# Regex for fenced code block start/end
# Matches lines that are only fence characters (``` or ~~~), optionally followed
# by a language identifier for opening fences.
FENCE_RE = re.compile(r'^(`{3,}|~{3,})(.*)?$')

# Inline link: [text](target) — negative lookbehind for ! to exclude image links
INLINE_LINK_RE = re.compile(r'(?<!!)\[([^\]]*)\]\(([^)]*)\)')

# Image link: ![alt](target)
IMAGE_LINK_RE = re.compile(r'!\[([^\]]*)\]\(([^)]*)\)')

# Reference definition: [label]: target (with optional title)
REFERENCE_DEF_RE = re.compile(r'^[ ]{0,3}\[([^\]]+)\]:\s+(.+)$')

# Reference link: [text][label]
REFERENCE_LINK_RE = re.compile(r'\[([^\]]+)\]\[([^\]]+)\]')

# Collapsed reference link: [text] (label equals text)
COLLAPSED_REF_RE = re.compile(r'(?<!\[)(\[([^\]]+)\])(?!\[|\(|\[)')

# ATX heading: # through ###### followed by space and text
ATX_HEADING_RE = re.compile(r'^(#{1,6})\s+(.*?)(?:\s+#+\s*)?$')


def split_out_fenced_blocks(
    lines: List[str],
) -> List[Tuple[int, str, bool]]:
    """Split lines into segments, marking which are inside fenced code blocks.

    Args:
        lines: List of lines from a Markdown file.

    Returns:
        List of (line_index_0_based, line_text, in_fence) tuples.
        in_fence is True if the line is inside a fenced code block.
    """
    result: List[Tuple[int, str, bool]] = []
    in_fence = False
    fence_char: str = ''

    for i, line in enumerate(lines):
        stripped = line.lstrip()

        # Check if this line is a fence delimiter
        fence_match = FENCE_RE.match(stripped)
        if fence_match and stripped[0] in ('`', '~'):
            fence_chars = fence_match.group(1)
            char = fence_chars[0]
            length = len(fence_chars)

            if not in_fence:
                # Opening fence
                in_fence = True
                fence_char = char
                result.append((i, line, True))
            else:
                # Closing fence: must be same character, at least as long
                # and consist of ONLY the fence character (possibly with trailing whitespace)
                if char == fence_char and length >= 3:
                    # Closing fence: line must be only fence chars + optional whitespace
                    rest = stripped[len(fence_chars):].rstrip()
                    if rest == '':
                        result.append((i, line, True))
                        in_fence = False
                        fence_char = ''
                        continue

        result.append((i, line, in_fence))

    return result


def extract_inline_links(
    segments: List[Tuple[int, str, bool]],
) -> List[Tuple[int, str, bool]]:
    """Extract all inline and image link targets from non-fence segments.

    Returns list of (line_index, target, is_image) for each link found.
    """
    links: List[Tuple[int, str, bool]] = []
    for line_idx, line_text, in_fence in segments:
        if in_fence:
            continue
        for m in IMAGE_LINK_RE.finditer(line_text):
            links.append((line_idx, m.group(2), True))
        for m in INLINE_LINK_RE.finditer(line_text):
            links.append((line_idx, m.group(2), False))
    return links


def extract_reference_definitions(
    segments: List[Tuple[int, str, bool]],
) -> dict:
    """Extract reference-style link definitions from non-fence segments.

    Returns a dict mapping lowercase label -> target string.
    Last definition wins for duplicate labels.
    """
    defs: dict = {}
    for line_idx, line_text, in_fence in segments:
        if in_fence:
            continue
        m = REFERENCE_DEF_RE.match(line_text)
        if m:
            label = m.group(1).lower()
            target = m.group(2).strip()
            defs[label] = target
    return defs


def extract_reference_links(
    segments: List[Tuple[int, str, bool]],
) -> List[Tuple[int, str]]:
    """Extract reference-style link usages from non-fence segments.

    Returns list of (line_index, label) for each [text][label] usage.
    """
    links: List[Tuple[int, str]] = []
    for line_idx, line_text, in_fence in segments:
        if in_fence:
            continue
        for m in REFERENCE_LINK_RE.finditer(line_text):
            links.append((line_idx, m.group(2)))
    return links


def extract_anchors(
    segments: List[Tuple[int, str, bool]],
) -> set:
    """Extract anchor slugs from ATX headings in non-fence segments.

    Returns a set of slug strings. Does NOT handle duplicate headings
    (not required by spec).
    """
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
