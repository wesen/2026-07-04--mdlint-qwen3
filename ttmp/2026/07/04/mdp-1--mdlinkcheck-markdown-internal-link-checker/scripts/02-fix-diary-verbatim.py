#!/usr/bin/env python3
"""Fix diary verbatim prompt for pandoc LaTeX compatibility.

The user prompt in the diary contained \n characters that pandoc's LaTeX
backend interpreted as invalid control sequences. This script replaces the
inline verbatim prompt with a fenced code block.

Usage:
    python scripts/02-fix-diary-verbatim.py
"""

import re
import sys
from pathlib import Path


def main():
    # Find the diary file
    base = Path(__file__).parent.parent
    diary = base / "01-investigation-diary.md"

    if not diary.exists():
        print(f"Error: diary not found at {diary}", file=sys.stderr)
        return 1

    content = diary.read_text(encoding="utf-8")

    # Replace inline verbatim (from **User prompt (verbatim):** to end of line)
    # with a fenced code block
    pattern = r'\*\*User prompt \(verbatim\):\*\* .*$'
    match = re.search(pattern, content, re.MULTILINE)

    if not match:
        print("Pattern not found — diary may already be fixed or formatted differently", file=sys.stderr)
        return 0

    start = match.start()
    end = match.end()

    new_text = """**User prompt (verbatim):**

```
/momdel

Create a new docmgr ticket to implement @TASK.md.txt .



Create  a detailed analysis / design / implementation guide that is for a new intern, explaining all the parts of the system needed to understand what it is, with prose paragraphs and bullet point sand
pseudocode and diagrams and api references and file references. It should be very clear and technical. Store in the ticket and the nupload to remarkable.



Keep a diary as you work and commit at appropriate intervals.
```"""

    content = content[:start] + new_text + content[end:]
    diary.write_text(content, encoding="utf-8")
    print(f"Fixed diary: replaced inline verbatim prompt with code block at position {start}-{end}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
