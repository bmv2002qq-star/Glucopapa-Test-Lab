# V4 Lite b518359 — technical acceptance evidence (2026-12-10)

## Exact tested revision

- V4 integration SHA: b5183597b5abf89806f91ff3ea629592a03ae746 (still integration head at verification).
- LAB execution SHA: c0a8c6a290e8e2481f02e173c7a01423375b01e7.
- CI: https://github.com/bmv2002qq-star/Glucopapa-Test-Lab/actions/runs/48460503859.
- GitHub completed successfully: 18/18 pre-gate jobs and aggregate gate (19/19 total).
- All 17 logical groups in conclusions.json report success, including both S02 controls and the previously blocked journal and linked-record routes.

## Evidence integrity

All 19 artifact ZIPs were downloaded and checked against the GitHub inventory SHA-256. All 19 ZIP CRC checks passed. Report assertion arrays contain 143 PASS and one intentional FAIL (S02 negative control). All 136 explicit per-assertion evidence digest references were checked against the corresponding ZIP members without missing references or mismatches. This independently verifies integrity and reported assertion counts; it does not constitute independent semantic re-execution of every test.

## Decision and limitations

Technical CI suite: PASS. Evidence integrity audit: PASS. The tested revision is the exact pinned candidate, not an aggregation of runs on different revisions.

The existing gate explicitly records productAcceptance NOT_RUN. This is a disposable synthetic engineering result, not approval for real patient use. Full product acceptance, M06 numerical engine / TC-CALC, actual V3 and final WORK isolation remain separate open gates. No clinical calculation was certified.

The public baseline LAB run (29/29) and Windows launcher run (2/2) are separate supporting evidence, not tests on the same LAB commit. The acceptance branch remains separate from main; no V4 production source was changed and no auxiliary features were added.
