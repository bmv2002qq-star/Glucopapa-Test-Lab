# Targeted input recheck evidence — 2026-12-10

Run: https://github.com/bmv2002qq-star/Glucopapa-Test-Lab/actions/runs/48459401087
LAB: db275dc97b9bf59a233b6fd812f142ed4037c6be
V4: 82f6825f0edb50a9a55267ab1edec687bce9f26f

| Suite | Artifact ID | ZIP SHA-256 | Verified assertions |
| --- | --- | --- | ---: |
| Journal | 16359119888 | 2307f1943870687301d2ab0ebbe956080a8e031e8130a707ed8682c6f244fbf8 | 12/12 |
| Linked record | 16360661961 | 61d759e3fbdeab31169197eef28b3aec18c485e872607780b4ab5e6b785c6243 | 17/17 |

Both ZIP CRC checks and SHA-256 comparisons to the GitHub inventory passed. Each of 29 nested report assertions was checked against its XML evidence: SHA-256, package, expected text or exact line, and PASS status. Root and nested reports record successful execution of the pinned V4 candidate.

The earlier blocked observations are closed for the scoped recheck only. Combined with the first run this is 18/18 successful pre-gate jobs across separate runs, not a single successful full run. The actual cause of reversed input has not been independently proven; no V4 code changes were made.

Current candidate b5183597b5abf89806f91ff3ea629592a03ae746 is under separate full technical test: https://github.com/bmv2002qq-star/Glucopapa-Test-Lab/actions/runs/48460503859 (LAB c0a8c6a290e8e2481f02e173c7a01423375b01e7). This record does not trigger a new run. Clinical calculations, final WORK, actual V3 and final product acceptance remain outside the established evidence.
