# Current V4 delta bfa9d89 — upstream evidence audit

Target bfa9d89b5aad299bd2ec5dd7b9ee17bcd0c65001; executable changes last committed at 547123d38e7b56a524c6177eea60a0e0408f1ab6; intervening commit changes only docs/V4_OPEN_CRITERIA.md (2 lines).

Upstream run 48469425839 artifact 16364309559 SHA-256 c31f252834ebebf598505d542cc6a9f5d0d8c77d340f83648ec5626d17103f83: downloaded, CRC and digest verified; six PASS checks including actual M02 and M03 transport, wrong package denial, ordinary same-signer M02 denial, unchanged fresh state before and after. Run 48469425905 artifact 16365699418 SHA-256 c45b38036a53d865dc508909206da58c36f1c5c6f52448d55561a9ba17cb4a09: downloaded, CRC and digest verified; both stale receipt lookups rejected after restore/restart, fresh signed records with own receipts and exactly three journal rows. Upstream functional CORE run 48469425853 successful (CI status only, no artifact inspected).

Only changed protected transport is replayed in LAB at exact target. No repeated full baseline or form restoration run; upstream form regression evidence inspected. This is existing V4 oracle replay, not independent expected-value authorship. No clinical, real profile, final WORK, or private restore acceptance. V4 68/80.
