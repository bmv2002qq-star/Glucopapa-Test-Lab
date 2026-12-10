# DEV24 public baseline evidence audit — 2026-12-10

Run: https://github.com/bmv2002qq-star/Glucopapa-Test-Lab/actions/runs/48458427514
LAB SHA: 67d4f496f52a44ec5942105440bc764115d4c1b9
V4 baseline SHA: a948e8d9e7e3ec99df403288b91338272e809c92

- GitHub jobs: 29/29 success, including aggregate gates.
- Downloaded all 28 listed artifacts; ZIP integrity checks passed on all 28 and calculated archive SHA-256 values matched the API inventory.
- Nested and root report assertion arrays: 143 PASS, one intentional negative-control FAIL.
- 136 evidence references with explicit per-assertion SHA-256 checked against archive members; no missing references or mismatches.
- This audit is limited to artifact integrity, reported assertions and scope; it is not a fresh execution or complete semantic revalidation of every check.
- Aggregate report explicitly states stageAcceptance NOT_ACCEPTED, productAcceptance NOT_RUN, actual V3 BLOCKED, M06 numerical engine NOT_VERIFIED, TC_CALC NOT_RUN, final WORK isolation PARTIAL.
- This baseline must not be substituted for the newer integration candidate. Current candidate follow-up run 48459401087 is separate.

No new auxiliary functions and no V4 source modifications.
