# GlucoPapa Test Lab

Independent V4 Lite laboratory, Android 16/API 36 disposable GitHub-hosted emulators only. No real CGM, patient data, medical calculations, private V3 source, or release credentials. Target V4 source is pinned to `a948e8d9e7e3ec99df403288b91338272e809c92`. Never install the Lab or a simulator on a real monitoring phone.

## Run

- Fresh full baseline: Actions → **LAB 0.2 full V4 independent suite** → Run workflow. Or use `gh workflow run full-v4.yml --ref main`. This launches independent suites in parallel on separate clean hosted environments. Each suite uploads its own evidence; the gate records workflow conclusions, not product acceptance. No automatic live device access.
- Individual checks: use the matching independent workflow in Actions.
- Historical authenticated evidence: Actions → **LAB 0.2 pinned evidence summary**, or `gh workflow run lab-summary.yml --ref main`. This re-audits archives pinned in `reference/evidence-lock-v02.json`; it does not launch Android.
- Local manual preview: open `app/index.html`. The preview APK uses a local WebView, has no network permission or ADB bridge, and exports manual configuration. Full test is disabled without an external runner. Preview results are not Android product evidence.

## Current scope and open items

S01–S08: independent observations cover initial empty profile, CGM and recovery, invalid data, meal and replay, synthetic recorded injection linkage, journal correction/totals/versions, and restart. S09: the isolated research COB/IOB JVM references and Android 16 fixtures passed; no connection to WORK or clinical validation is claimed. S10: disposable APK identity, occupied emulator refusal, grant/revoke, and known-marker technical APK inspection have successful evidence; foreign-signed M01 product rejection and trusted replacement passed on API36 (run 48360553851). Final production WORK APK and real-profile exclusion are not fully certified. No real profile is used to test isolation.

The 17 pinned 0.2 historical archives passed re-audit (48364582404), the fresh full V4 baseline passed (48362509498), and the 17 fresh archives passed re-audit (48366614582). Results are separate from full product acceptance. Full 0.2 acceptance, V3 integration, clinical validity and production installation readiness are not claimed.

Status meanings: PASS = observed required checks for the named scope; FAIL = observed contradiction; BLOCKED = inaccessible route or missing prerequisite; HARNESS_ERROR = test apparatus error; NOT_RUN = not executed. A successful smoke or archive audit is not automatically a product scenario PASS.

Secondary-user refusal passed on a disposable emulator (run 48363568728). This is a separate synthetic guard test, not a proof that all possible real-profile configurations are detected. It is not part of the initial full baseline; its archive is pinned in the historical audit.

## Stage 0.3

- Host numerical fixtures: `research-numeric.yml`, including two intentionally wrong references; Android numeric fixtures: `research-numeric-android.yml` (M04 and M05).
- M06 input contract: `research-m06.yml` and `research-m06-android.yml`; 14 fixed cases and two rejected external intents passed. There is no verified numerical engine or TC-CALC result.
- V3 admission and launch harness checks use only public LAB fixtures. Actual V3 Android execution is BLOCKED pending an authorized isolated private test build/runner. No private checkout in public CI.
- `lab-summary-v03.yml` re-audits pinned stage 0.3 archives without executing downloaded content. All seven archives passed (48376797924).
- [Stage readiness and private handoff](docs/stage-readiness.md).

Run all public 0.3 research groups: Actions → **LAB 0.3 full public research suite** → Run workflow, or `gh workflow run full-research.yml --ref main`. The gate records public CI conclusions, not a V3 execution or stage acceptance.

## Unified public suite (Dev23)

Actions → **LAB 1.0 full public suite** → Run workflow, or `gh workflow run full-public.yml --ref main`. Runs the existing 0.2 baseline, public 0.3 research and synthetic Android user isolation workflows in parallel. Each retains its own evidence archive; the final gate records only CI conclusions. Standalone baseline is now manual or reusable to prevent a duplicate full baseline when its wrapper changes. The local browser launcher now supports the unified scope by default and research-only mode as an option. V3 remains BLOCKED, M06 numerical engine NOT_VERIFIED and final WORK isolation PARTIAL; stage/product acceptance is not claimed. The initial full execution failed and its retry passed replay but failed SDK image preparation before the foreign-signature test. A subsequent standalone foreign-signature run passed (48456722490). A fresh combined run is required.

## Portable browser launcher (Dev24)

See [Russian startup guide](START_RU.md). `LAB_view.cmd` starts read-only; `LAB_run.cmd` requires Python and an authenticated GitHub CLI. The portable package workflow builds from tracked public source and checks the extracted launcher in read-only mode on Linux. Windows CMD execution is not yet verified. The actual V3 run, numerical M06 and final WORK remain outside confirmed acceptance.

## Current V4 scoped regression — 10.12.2026

LAB commit `00195bfe0490d4034e8a0653dfca18a98c9565b1`, V4 source `cd368a4f112daa6901cb850a9fedec496c1ac24e`, [run 48543222849](https://github.com/bmv2002qq-star/Glucopapa-Test-Lab/actions/runs/48543222849): PASS on disposable Android 16 (API 36).

| Independent suite | Observations | Evidence artifact |
|---|---:|---:|
| Journal | 12/12 PASS | 16403874441 |
| Injection linkage | 17/17 PASS | 16404174774 |
| Journal revoke/regrant | 12/12 PASS | 16403654665 |
| Scoped conclusions | PASS | 16404932493 |

All 41 observation XML files were checked against their recorded SHA-256 digests and parsed successfully. The journal PID remained 4192 before and after revocation. Each suite reported the exact V4 source revision and verified its disposable build. This is scoped regression evidence, not final product or clinical acceptance. No change to the 68/80 V4 technical acceptance count follows from these results. Signed owner APK acceptance, physical CGM, V3 coexistence and the M06 numerical engine remain outstanding. No repeat of these unchanged suites is required merely to refresh status.
