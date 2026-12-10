# V4 acceptance evidence audit — 2026-12-10

Scope: disposable synthetic engineering tests only; no clinical or release acceptance.

- V4 tested: `82f6825f0edb50a9a55267ab1edec687bce9f26f`.
- LAB tested: `52144bb50f3602e3531f900aedb34a57febd7cdd`.
- CI: https://github.com/bmv2002qq-star/Glucopapa-Test-Lab/actions/runs/48458280831
- 18 pre-gate jobs: 16 succeeded, two blocked (journal, linked-record); aggregate gate failed.
- All 19 downloaded artifact ZIP SHA-256 values matched the GitHub artifact listing; all 19 ZIP CRC checks passed.
- Nested reports contain 116 PASS assertions and one intentional FAIL in the S02 negative control. 109 recorded per-assertion evidence SHA-256 references were verified against their archive members with zero mismatches. These counts are scoped to nested report assertions, not overall test coverage.
- Journal artifact 16359508036: last UI is the journal rather than the meal entry field; blocked after one recorded assertion.
- Linked-record artifact 16360096988: quantity field shows 24 when 42 was requested; blocked after one recorded assertion. Cause not yet proven.
- Targeted recheck: https://github.com/bmv2002qq-star/Glucopapa-Test-Lab/actions/runs/48459401087, LAB `db275dc97b9bf59a233b6fd812f142ed4037c6be`, same pinned V4. Do not claim fixed until new evidence passes.
- Current integration head at comparison: `b5183597b5abf89806f91ff3ea629592a03ae746`; compare against tested target shows three commits, seven changed paths, all documentation or M01 Android test files. This is source comparison, not execution of the new SHA.
- Actual Windows launcher CI: https://github.com/bmv2002qq-star/Glucopapa-Test-Lab/actions/runs/48458812968, both package and Windows launcher jobs succeeded.

Remaining: authenticate and examine recheck evidence, validate exact current candidate in isolated environment, and record final scoped acceptance separately. M06 numerical engine, actual V3, and final WORK isolation are not certified by this audit. No acceptance rules relaxed; no real medical data.
