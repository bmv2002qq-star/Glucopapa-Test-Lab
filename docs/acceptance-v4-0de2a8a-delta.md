# V4 delta acceptance — 2026-12-10

Target 0de2a8acbe003e8e2d9efc55bc094eb1d4c38de0; current integration head 0a8ab31793e238cfc8fb437b93e39cc37bf3d357 differs only in docs/V4_OPEN_CRITERIA.md. LAB commit a48cde68dcd74a3e1225ebc79e9250ffda0d7a4c. Run https://github.com/bmv2002qq-star/Glucopapa-Test-Lab/actions/runs/48467493173, 3/3 jobs successful.

Actual downloaded archives: SHA-256 compared to GitHub artifact inventory; ZIP CRC clean, exact source revision in each report.
- Plan S05: 16363129371, 81a5fb2813a4d8b35d40ffab25b1b7c5af019db26a07b881a7ed0e848d25ce57. 19/19 unique assertions, exact expected/actual match, 19 referenced XML hashes verified and XML parsed. Plan/fact separation, pending retry, unknown nutrition; post-commit retry not tested by this suite.
- Injection S06: 16364163108, ef933cf6de4df66f965f1d7c94c91bb6e23b006df4d26c6048d84accad37ac95. 17/17 unique assertions, exact expected/actual match, 17 referenced XML hashes verified and XML parsed. Known/unknown meal link, receipt, restart; voided meal case not run in this suite.
- Technical separation S10: 16363702345, 1dde6f099fd316db3de94d1d929327dadd973ce72dcac4ec2340e4107730bda2. 4/4 known-marker scans of disposable APKs. Not a proof of absence of every possible test artifact.

Total 40 scoped checks, 36 referenced XML digests verified. Each Android test used a fresh isolated API36 emulator and independently built disposable kit. No new LAB application functionality. Product acceptance remains NOT_RUN. No clinical calculations or validation. V4 readiness 68/80 per developer's current criteria. No new program changes after the tested target; do not repeat the same suite merely to generate activity. Protected Binder transport has separate developer test evidence, not independently verified by these ordinary-route suites. Final owner-signed WORK, ordinary recovery and physical device acceptance remain open.
