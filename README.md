# GlucoPapa Test Lab

Independent V4 Lite laboratory, Android 16/API 36 disposable GitHub-hosted emulators only. No real CGM, patient data, medical calculations, private V3 source, or release credentials. Target V4 source is pinned to `a948e8d9e7e3ec99df403288b91338272e809c92`. Never install the Lab or a simulator on a real monitoring phone.

## Run

- Fresh full baseline: Actions → **LAB 0.2 full V4 independent suite** → Run workflow. Or use `gh workflow run full-v4.yml --ref main`. This launches independent suites in parallel on separate clean hosted environments. Each suite uploads its own evidence; the gate records workflow conclusions, not product acceptance. No automatic live device access.
- Individual checks: use the matching independent workflow in Actions.
- Historical authenticated evidence: Actions → **LAB 0.2 pinned evidence summary**, or `gh workflow run lab-summary.yml --ref main`. This re-audits archives pinned in `reference/evidence-lock-v02.json`; it does not launch Android.
- Local manual preview: open `app/index.html`. The preview APK uses a local WebView, has no network permission or ADB bridge, and exports manual configuration. Full test is disabled without an external runner. Preview results are not Android product evidence.

## Current scope and open items

S01–S08: independent observations cover initial empty profile, CGM and recovery, invalid data, meal and replay, synthetic recorded injection linkage, journal correction/totals/versions, and restart. S09 COB/IOB TEST is deferred to 0.3. S10: disposable APK identity, occupied emulator refusal, grant/revoke, and known-marker technical APK inspection have successful evidence; foreign-signed M01 product rejection and trusted replacement passed on API36 (run 48360553851). Final production WORK APK and real-profile exclusion are not fully certified. No real profile is used to test isolation.

At this revision the 15 pinned historical archives passed re-audit (run 48360553802). A full baseline is triggered when its workflow file changes; results are separate from historical evidence. Full 0.2 acceptance, V3 integration, clinical validity and production installation readiness are not claimed.

Status meanings: PASS = observed required checks for the named scope; FAIL = observed contradiction; BLOCKED = inaccessible route or missing prerequisite; HARNESS_ERROR = test apparatus error; NOT_RUN = not executed. A successful smoke or archive audit is not automatically a product scenario PASS.

Secondary-user refusal passed on a disposable emulator (run 48363568728). This is a separate synthetic guard test, not a proof that all possible real-profile configurations are detected. It is not part of the initial full baseline; its archive is pinned in the historical audit.
