#!/usr/bin/env python3
"""Quick smoke test for mdlinkcheck implementation.

Run after building the package to verify core behaviors before
running the full acceptance test suite.

Usage:
    python scripts/01-smoke-test.py
"""

import subprocess
import sys
import json
import tempfile
import textwrap
from pathlib import Path

REPO = "."


def run(args, cwd=None):
    if cwd is None:
        cwd = REPO
    r = subprocess.run(
        [sys.executable, "-m", "mdlinkcheck", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=60,
    )
    return r


def write(root, relpath, content):
    p = Path(root) / relpath
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(textwrap.dedent(content), encoding="utf-8")
    return p


def main():
    tmp = Path(tempfile.mkdtemp())
    print(f"temp dir: {tmp}\n")

    passed = 0
    failed = 0

    tests = []

    # 1. broken relative link
    write(tmp, "a.md", "[gone](missing.md)\n")
    r = run(["--json", str(tmp)])
    data = json.loads(r.stdout)
    ok = r.returncode == 1 and len(data["broken"]) == 1 and data["broken"][0]["reason"] == "missing-file"
    tests.append(("broken relative link", ok))

    # 2. valid relative link
    write(tmp, "a.md", "[ok](docs/b.md)\n")
    write(tmp, "docs/b.md", "# B\n")
    r = run(["--json", str(tmp)])
    data = json.loads(r.stdout)
    ok = r.returncode == 0 and data["links_checked"] >= 1
    tests.append(("valid relative link", ok))

    # 3. external links skipped
    tmp2 = Path(tempfile.mkdtemp())
    write(tmp2, "a.md", "[web](https://example.com/x)\n[web2](http://example.com)\n[mail](mailto:x@y.z)\n")
    r = run(["--json", str(tmp2)])
    data = json.loads(r.stdout)
    ok = r.returncode == 0 and data["links_skipped"] == 3 and data["links_checked"] == 0
    tests.append(("external links skipped", ok, f"checked={data['links_checked']}, skipped={data['links_skipped']}"))

    # 4. empty target
    tmp3 = Path(tempfile.mkdtemp())
    write(tmp3, "a.md", "[x]()\n")
    r = run(["--json", str(tmp3)])
    data = json.loads(r.stdout)
    ok = r.returncode == 1 and data["broken"][0]["reason"] == "empty-target"
    tests.append(("empty target broken", ok))

    # 5. same file anchor valid
    tmp4 = Path(tempfile.mkdtemp())
    write(tmp4, "a.md", "# My Title\n\n[jump](#my-title)\n")
    r = run(["--json", str(tmp4)])
    data = json.loads(r.stdout)
    ok = r.returncode == 0
    tests.append(("same file anchor valid", ok))

    # 6. same file anchor broken
    tmp5 = Path(tempfile.mkdtemp())
    write(tmp5, "a.md", "# Title\n\n[jump](#nope)\n")
    r = run(["--json", str(tmp5)])
    data = json.loads(r.stdout)
    ok = r.returncode == 1 and data["broken"][0]["reason"] == "missing-anchor"
    tests.append(("same file anchor broken", ok))

    # 7. cross-file anchor slug
    tmp6 = Path(tempfile.mkdtemp())
    write(tmp6, "a.md", "[faq](b.md#faq--help)\n[bad](b.md#faq-help)\n")
    write(tmp6, "b.md", "## FAQ & Help\n")
    r = run(["--json", str(tmp6)])
    data = json.loads(r.stdout)
    reasons = {(b["target"], b["reason"]) for b in data["broken"]}
    ok = r.returncode == 1 and ("b.md#faq-help", "missing-anchor") in reasons and not any(
        t == "b.md#faq--help" for t, _ in reasons
    )
    tests.append(("cross-file anchor slug", ok, reasons))

    # 8. fenced block ignored
    tmp7 = Path(tempfile.mkdtemp())
    write(tmp7, "a.md", "# A\n\n```markdown\n[broken](nope.md)\n```\n\n~~~\n[also broken](nada.md)\n~~~\n")
    r = run(["--json", str(tmp7)])
    data = json.loads(r.stdout)
    ok = r.returncode == 0 and data["broken"] == []
    tests.append(("fenced block ignored", ok))

    # 9. undefined reference
    tmp8 = Path(tempfile.mkdtemp())
    write(tmp8, "a.md", "[x][nodef]\n")
    r = run(["--json", str(tmp8)])
    data = json.loads(r.stdout)
    ok = r.returncode == 1 and data["broken"][0]["reason"] == "undefined-reference"
    tests.append(("undefined reference", ok))

    # 10. image link checked
    tmp9 = Path(tempfile.mkdtemp())
    write(tmp9, "a.md", "![missing image](img/nope.png)\n")
    r = run(["--json", str(tmp9)])
    data = json.loads(r.stdout)
    ok = r.returncode == 1 and data["broken"][0]["reason"] == "missing-file"
    tests.append(("image link checked", ok))

    # 11. line numbers 1-indexed
    tmp10 = Path(tempfile.mkdtemp())
    write(tmp10, "a.md", "# Title\n\nsome text\n[bad](gone.md)\n")
    r = run(["--json", str(tmp10)])
    data = json.loads(r.stdout)
    ok = data["broken"][0]["line"] == 4
    tests.append(("line numbers 1-indexed", ok, data.get("broken")))

    # 12. heading in fence produces no anchor
    tmp11 = Path(tempfile.mkdtemp())
    write(tmp11, "b.md", "Real content.\n\n```\n# Fake Heading\n```\n")
    write(tmp11, "a.md", "[x](b.md#fake-heading)\n")
    r = run(["--json", str(tmp11)])
    data = json.loads(r.stdout)
    ok = r.returncode == 1 and data["broken"][0]["reason"] == "missing-anchor"
    tests.append(("heading in fence no anchor", ok))

    print("Smoke tests:")
    for t in tests:
        name = t[0]
        ok = t[1]
        detail = t[2] if len(t) > 2 else ""
        status = "PASS" if ok else "FAIL"
        print(f"  [{status}] {name}: {detail}")
        if ok:
            passed += 1
        else:
            failed += 1

    print(f"\n{passed}/{passed + failed} passed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
