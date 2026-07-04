# Changelog

## 2026-07-04

- Initial workspace created


## 2026-07-04

Step 1: Spec analysis — read TASK.md.txt and test_acceptance.py, created docmgr ticket mdp-1, wrote comprehensive implementation guide for interns (15 sections covering architecture, frozen slug algorithm, link classification, fenced-block exclusion, ignore-glob semantics, JSON/human output, test strategy, phased implementation plan, API references, decision records, ASCII diagrams, and pseudocode)

### Related Files

- /home/manuel/code/wesen/2026-07-04--mdlint-qwen3/ttmp/2026/07/04/mdp-1--mdlinkcheck-markdown-internal-link-checker/design-doc/01-implementation-guide-for-new-interns.md — Design doc created


## 2026-07-04

Implementation complete: 26/26 acceptance tests passing. Package: mdlinkcheck/ with 5 modules (~560 lines, stdlib-only Python 3.11+). README.md written. Scripts saved in scripts/ folder.

### Related Files

- /home/manuel/code/wesen/2026-07-04--mdlint-qwen3/README.md — User documentation
- /home/manuel/code/wesen/2026-07-04--mdlint-qwen3/mdlinkcheck/__main__.py — CLI entry point and orchestration
- /home/manuel/code/wesen/2026-07-04--mdlint-qwen3/mdlinkcheck/parse.py — Fenced-block exclusion
- /home/manuel/code/wesen/2026-07-04--mdlint-qwen3/mdlinkcheck/report.py — JSON and human-readable output
- /home/manuel/code/wesen/2026-07-04--mdlint-qwen3/mdlinkcheck/resolve.py — Slug algorithm

