# Android LAB → V4 integration admission

Source inspected: V4 f1090064c36e1dc79420bbf5117a4576fa48b1a5. LAB native Dev19 uses existing S02 fixture and normal24 independent reference; productExecuted=false.

Existing reusable V4 evidence paths:
- tests/work-cgm-loopback/LoopbackInstrument.java and run.sh: isolated Android HTTP reader contract, localhost fixture, unverified-source result, no history or writes. This instrumentation runs in its own QA APK, not the installed CORE.
- tests/work-apk/build-entry-probe.sh: disposable CORE/M01/M02/M03 test kit on hosted emulator. Not owner production signing or phone install candidate.
- core/working/AndroidManifest.xml: actual CORE journal/offer/receipts interfaces are intended for designated modules and are not a LAB test contract.
- core/src/debug/java/org/glukopapa/v4/lite/g0/core/SyntheticReadProvider.java: debug G0 synthetic reader only; not evidence of a current working V4 LAB writer or read port.

Decision: do not reuse protected WORK interfaces as an unrestricted laboratory API, impersonate approved modules or xDrip, or remove emulator checks without a separately verified isolation design. Keep current V4 production code unchanged. The next integration deliverable requires an explicit TEST-only contract from the V4 side, or a separately built test adapter using isolated package IDs, fixture-only input and observations from actual TEST execution. Define exact protocol, pinned signing identities and fixture-only profile, bounded scenario IDs, request/run IDs and typed responses. No arbitrary records or live patient data. Negative admission cases: absent test package, wrong signer/version, WORK installed in the same test profile, malformed or repeated request. All must fail closed. No treatment calculation, external network access or clinical acceptance. Reuse existing loopback and journal scenarios; do not claim a two-APK phone test until both exact APKs and their isolation are proven. A physical phone may be used later only with an isolated test profile and approved test-only kit; emulator restriction remains for current Dev19. Windows scope frozen.

First Dev19 run 48488812464 compiled, installed and launched; blocked before fixture execution by incorrect bottom-nav selector. Artifact 16373836820 verified SHA256 0e7090805e1328c65e9d726e34ba62e86a8bb4fc5360b6ea8f6ebb5da3a3547d and CRC. Exact XML shows clickable Testing button. Selector corrected in 64127c271f7f434fbdae24785171476fac23073d; run 48489660796 pending at time of this record.
