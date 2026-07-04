#!/usr/bin/env python3
"""Run the full mdlinkcheck acceptance test suite.

The acceptance test file (test_acceptance.py) is held-out — it defines the
frozen contract. Run against this repo:

    MDLC_REPO=/path/to/repo python scripts/04-run-acceptance-tests.py

Or using pytest directly:

    MDLC_REPO=/path/to/repo python -m pytest test_acceptance.py -v
"""

import os
import subprocess
import sys


def main():
    repo = os.environ.get("MDLC_REPO", ".")
    
    if not os.path.isdir(repo):
        print(f"Error: repo not found at {repo}", file=sys.stderr)
        return 1

    cmd = [
        sys.executable, "-m", "pytest",
        "test_acceptance.py",
        "-v",
    ]

    env = os.environ.copy()
    env["MDLC_REPO"] = repo

    print(f"Running acceptance tests against: {repo}")
    print(f"Command: {' '.join(cmd)}\n")

    result = subprocess.run(cmd, env=env)
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
