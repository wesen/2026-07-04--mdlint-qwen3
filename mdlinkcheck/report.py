"""Report output: JSON and human-readable formats.

This module handles:
- Serializing scan results to JSON matching the frozen schema.
- Formatting scan results as human-readable text.
"""

import json
from dataclasses import asdict
from typing import List


class LinkIssue:
    """Represents a broken link found during scanning."""

    __slots__ = ('file', 'line', 'target', 'reason')

    def __init__(self, file: str, line: int, target: str, reason: str):
        self.file = file
        self.line = line
        self.target = target
        self.reason = reason

    def to_dict(self) -> dict:
        return {
            'file': self.file,
            'line': self.line,
            'target': self.target,
            'reason': self.reason,
        }


class ScanResult:
    """Aggregate results from a complete scan run."""

    __slots__ = ('files_scanned', 'links_checked', 'links_skipped', 'broken')

    def __init__(
        self,
        files_scanned: int,
        links_checked: int,
        links_skipped: int,
        broken: List[LinkIssue],
    ):
        self.files_scanned = files_scanned
        self.links_checked = links_checked
        self.links_skipped = links_skipped
        # Sort broken by (file, line) ascending — required by spec
        self.broken = sorted(broken, key=lambda x: (x.file, x.line))

    def to_dict(self) -> dict:
        return {
            'files_scanned': self.files_scanned,
            'links_checked': self.links_checked,
            'links_skipped': self.links_skipped,
            'broken': [issue.to_dict() for issue in self.broken],
        }


def to_json(result: ScanResult) -> str:
    """Serialize a ScanResult to a JSON string.

    Args:
        result: The scan results to serialize.

    Returns:
        JSON string matching the frozen schema.
    """
    return json.dumps(result.to_dict(), indent=2)


def to_human(result: ScanResult) -> str:
    """Format a ScanResult as human-readable text.

    Format:
        Link check complete: N files scanned, N links checked, N skipped, N broken

        ✗ file:line  [target] → reason
        ...

    Args:
        result: The scan results to format.

    Returns:
        Human-readable string.
    """
    lines = []
    broken_count = len(result.broken)
    lines.append(
        f"Link check complete: {result.files_scanned} files scanned, "
        f"{result.links_checked} links checked, "
        f"{result.links_skipped} skipped, "
        f"{broken_count} broken"
    )

    for issue in result.broken:
        lines.append(
            f"  {issue.file}:{issue.line}  [{issue.target}] → {issue.reason}"
        )

    return '\n'.join(lines)
