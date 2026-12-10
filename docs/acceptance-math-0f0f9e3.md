# Research acceptance evidence — V4 0f0f9e3, 2026-12-10

V4 SHA: 0f0f9e3660c931d1f70f78405c7c440907d8dc45
LAB SHA: 3d231e9c60bc8fa90657d30a8a67dc75a565d088
Run: https://github.com/bmv2002qq-star/Glucopapa-Test-Lab/actions/runs/48462073372 — attempt 2, 5/5 successful jobs.
Initial host failure: both Maven Central endpoints unavailable, HARNESS_ERROR. Retried unchanged host job successfully; the failure is retained in the artifact inventory and is not an arithmetic failure.

| Successful artifact | ID | SHA-256 |
| --- | --- | --- |
| COB/IOB host | 16361993630 | 0db8cdf521f89b6abec962ab754859262b8d33ba386766494cc07372c24304b2 |
| COB Android | 16362571466 | 18b6ff418afa167e209932f44befd0690687279e06f574b1961cd8a61b11b307 |
| IOB Android | 16362940024 | 62fb05916fa9bd18833b1f974576e83b84c734cdffd271c1ee8a134fe7987d0a |
| M06 host | 16362040671 | 843d4b68a40bb97075ec11523a0052064aa15af030637e2f0fd7095ea98392c6 |
| M06 Android | 16362242532 | ecca00e9e94f72db62dd8bdcebf4e8eecf9f015c3c1405634555d51ba0d6cb30 |

All five successful archive digests and ZIP CRCs verified. All five reports match the exact target SHA and report PASS; 35 top-level checks pass.

Host report: 104 COB batch/model results, 364 scalar comparisons, 104 incomplete-inventory refusals; 48 IOB batch results, 96 scalar comparisons, 96 incomplete-history refusals. Count each distinct reported corpus once, not twice for re-execution and positive control. Both deliberately modified numerical references were rejected. Dependency pin 1e56d7b058d28b65abd256b8458e3885b674c1d588fa43cd7d1cbb9c7ef2b308 matched. These are synthetic reference-model comparisons, not clinical accuracy measures.

M06 Android: 14 fixed input scenarios, two denied external intents, shared producer input gate, isolated APK/device and cleanup. M06 reports explicitly state numericalEngine NOT_VERIFIED and TC_CALC NOT_RUN. No dose output certified, no final WORK or clinical acceptance.

No V4 code modified. No auxiliary LAB features added. Technical CI and research evidence are distinct; historical baseline and current candidate results are not a final product release.
