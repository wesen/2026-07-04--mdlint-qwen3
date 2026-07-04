#!/usr/bin/env python3
"""Fix docmgr frontmatter for manually-written markdown documents.

When documents are written directly (not via docmgr doc add), the frontmatter
gets overwritten with empty default values. This script restores correct
metadata.

Usage:
    python scripts/03-fix-frontmatter.py <doc-type> <title> <doc-path>
    
Examples:
    python scripts/03-fix-frontmatter.py design-doc "Implementation Guide" ttmp/.../design-doc/01-guide.md
    python scripts/03-fix-frontmatter.py reference "Investigation Diary" ttmp/.../reference/01-diary.md
"""

import re
import sys
from pathlib import Path


def main():
    if len(sys.argv) < 4:
        print(
            "Usage: python scripts/03-fix-frontmatter.py <doc-type> <title> <doc-path>",
            file=sys.stderr,
        )
        return 1

    doc_type = sys.argv[1]
    title = sys.argv[2]
    doc_path = Path(sys.argv[3])

    if not doc_path.exists():
        print(f"Error: file not found at {doc_path}", file=sys.stderr)
        return 1

    content = doc_path.read_text(encoding="utf-8")

    # Find and replace the YAML frontmatter block
    match = re.match(r"^---\n(.*?^---\n)", content, re.DOTALL | re.MULTILINE)
    if not match:
        print("No frontmatter found — file may not have YAML frontmatter", file=sys.stderr)
        return 1

    body_start = match.end()
    body = content[body_start:]

    new_front = f"""---
Title: "{title}"
Ticket: mdp-1
Status: active
Topics:
    - python
    - cli
    - markdown
    - link-checker
    - stdlib-tool
DocType: {doc_type}
Intent: long-term
Owners: []
RelatedFiles: []
ExternalSources: []
Summary: >
  {title}
LastUpdated: 2026-07-04T17:01:00Z
---

"""

    new_content = new_front + body
    doc_path.write_text(new_content, encoding="utf-8")
    print(f"Fixed frontmatter for: {doc_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
