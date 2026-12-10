# LAB engineering acceptance — 2026-12-10

Decision: accepted for independent synthetic V4 testing through GitHub Actions; freeze feature development. Full owner-authorized Windows UI dispatch acceptance remains NOT_RUN. This is not acceptance of GlucoPapa V4 Lite for treatment, V3 private execution, or final WORK.

| Gate | Result | Evidence |
|---|---|---|
| Public baseline/research orchestrator | PASS | 48458427514, 29/29 jobs |
| Portable packaging and Windows read-only CMD / local HTTP lifecycle | PASS | 48458812968, 2/2 jobs |
| Actual Chrome UI with synthetic GitHub transport | PASS | 48482156681, four PASS markers |
| Exact portable package manifest | PASS | 61/61 file SHA-256, ZIP CRC clean |
| Extracted portable package, local HTTP, exact UI, isolated SQLite | PASS | Fresh local smoke, 2026-12-10 |
| Actual LAB V4 target CI | PASS within named scope | 48471702928, 48480225068 |
| Actual owner-authenticated LAB_run.cmd to GitHub and report return | NOT_RUN | Owner local authenticated gh unavailable in this environment |
| Android preview APK live dispatch | OUT_OF_SCOPE | No network/runner bridge by design |
| V3 actual private execution, M06 numerical, final WORK | BLOCKED/NOT_RUN | Product prerequisites not satisfied |

Portable code commit d9c9a654f4b48dfad9520cb75bc985ed98f6e282. Original package artifact 16358994887 ZIP SHA-256 79e4cff2c5158c8ee4cdffd59cde7eaad84ece6acf0d05bdb4fa992c05653fce. Delivered portable ZIP SHA-256 30cb5fea524a2636fb3ef4f15afd15615776e2d75210bab3ef87083d88bbc834 (151409 bytes; same inner file bytes as original). Chrome test code commit 3f5a6849ee1a466c8389cf6b9163cc2989ba088b. Artifact 16369648431 downloaded, CRC verified, SHA-256 333003d790a4970c3a327b4fdf58a3eeb28f52f12cdf1c37817cc74600512e97. Four markers: cancel without dispatch; one confirmed dispatch and duplicate prevention; verified report display; saved report reopened. GitHub transport was stubbed, not live.

Important: portable launcher still targets main's fixed historical public baseline, not automatically latest V4. Current integration testing uses existing LAB acceptance branches pinned to the exact target commit. Do not rerun historical full suite solely for a green badge. Do not mistake UI preview for a runner. To verify owner-authenticated Windows launcher when genuinely needed, owner can authorize gh locally, start LAB_run.cmd and complete a confirmed launch and verified report retrieval. Never request tokens or actual patient data.

Operational rules: only this chat develops LAB. Each subsequent increment reviews latest V4, independently checks already-completed functionality, module interactions and boundary conditions, reproduces defects and files precise reports for V4 developer. While CI runs, inspect another independent target area. Existing successful checks are not repeated absent meaningful changes or a specific independent hypothesis. LAB changes limited to blockers affecting actual tests. No additional features or product source changes. 
