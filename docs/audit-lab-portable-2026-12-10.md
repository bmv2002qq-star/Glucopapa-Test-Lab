# GlucoPapa Test Lab portable acceptance audit — 2026-12-10

Scope: delivered ZIP, exact bytes with SHA-256 30cb5fea524a2636fb3ef4f15afd15615776e2d75210bab3ef87083d88bbc834, declared LAB commit d9c9a654f4b48dfad9520cb75bc985ed98f6e282. Fresh checks performed on extracted ZIP in isolated temporary directories. Same author as the implementation; not an external independent human review. No production code modified, no live credentials or patient data used.

## Verified positives
- ZIP CRC clean. All 61 manifest-listed files hash correctly; one additional file is the manifest itself. Every file byte equals the original inner package of artifact 16358994887.
- Offline CLI S02: normal24 reference 10/10 PASS; intentionally negative reference FAIL, exit 1. Product remains BLOCKED in both.
- Actual loopback HTTP: foreign Origin and wrong CSRF each 403; no unauthorized dispatch.
- Report validator: valid synthetic report accepted; five mutated controls rejected (wrong SHA, wrong run ID, false product acceptance, wrong target, missing job).
- SQLite persists active request on restart, snapshot backup successful, snapshot dispatch disabled.
- Existing Chrome run 48482156681 4/4 markers; actual downloaded artifact 16369648431 SHA-256 333003d790a4970c3a327b4fdf58a3eeb28f52f12cdf1c37817cc74600512e97. Prior run used synthetic GitHub transport. Fresh local Chromium replay blocked by environment ERR_BLOCKED_BY_ADMINISTRATOR, not evidence of product defect.
- Existing Windows run 48458812968 and public suite 48458427514 successful; no fresh Windows or Android end-to-end run in this audit.

## LAB-A01 HIGH — stale V4 target in delivered UI
runner/core.py:6 TARGETS['V4']=a948e8d9e7e3ec99df403288b91338272e809c92; runner/local_ci.py Session.dispatch uses fixed workflow and main, no target selector; full-public.yml calls fixed suites. Current V4 integration head observed 3c96eef455e5acf63c680b637d3d1073f63fe69e. The portable UI cannot submit the latest target. Separate acceptance branches can test it, but not through delivered launcher. Reproduction: compare source pin and current integration head; inspect dispatch arguments. A verified latest target selection/pin must be carried through build, report, and acceptance, not silently substitute a historical PASS.

## LAB-A02 HIGH — indefinite block after a definitely rejected launch
runner/local_ci.py Session.dispatch catches all exceptions, persists SUBMIT_UNKNOWN; refresh returns unchanged if no correlated runs; runner/ci_ledger.py one_active blocks both modes. Fresh local HTTP stub deterministically rejected the command before sending a request. /api/ci/dispatch returned 200 SUBMIT_UNKNOWN with runId null; refresh with empty list kept state; second dispatch 409; new Session with same database still unresolved; other mode disabled. No supported reconciliation/terminal path for this definite non-submission. Do not auto-retry ambiguous requests or clear active records blindly. Require distinguishable definite rejection or operator-assisted independently verified reconciliation, preserving one-active invariant.

## LAB-A03 MEDIUM — visible offline feature not connected
app/index.html offline controls request /api/status and /api/offline; runner/local_ci.py exposes only /api/ci/* and root. Fresh GET /api/status and POST /api/offline both 404. Offline CLI works. START_RU.md acknowledges disconnected Dev10, so this is a feature integration gap, not a concealed result. Either connect the existing read-only synthetic runner correctly, or remove/clearly mark the unavailable control without creating additional features.

## LAB-A04 HIGH acceptance gap — live owner-authenticated launcher
Windows read-only CMD, local HTTP/SQLite, and Chrome with stub passed. No actual authorized LAB_run.cmd -> GitHub dispatch -> correlated completion -> archive download on owner's PC. Verify one real current scoped launch without sharing token. No claim of actual live UI dispatch yet.

## LAB-A05 MEDIUM — documentation and report scope
docs/local-ci.md opening claims only full-research and describes durable tracking as future, later paragraphs contradict; docs/stage-readiness.md says interactive bridge NOT_RUN while browser-stub PASS is now known. Portable report shows group-level conclusions rather than complete scenario-by-scenario evidence. Keep historical baseline, latest tested source, group status, and actual per-scenario evidence distinct; don't represent CI success as V4 acceptance.

## Decision
Usable independent CI testing infrastructure. Final standalone LAB acceptance NOT_ACCEPTED pending A01, A02, and A04 plus explicit resolution of A03 and A05. No feature expansion, no additional redundant test suite. No V3 actual private execution, M06 numerical engine, final WORK or clinical acceptance implied. Correct previous overly broad acceptance status.
