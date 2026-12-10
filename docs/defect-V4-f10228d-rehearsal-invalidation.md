# LAB defect V4-TEST-REHEARSAL-01 — OPEN

Target f10228d59b4f680e5ff989083899313b8a552a23, earlier b909d0b52ffef0ffc26cb6965387320c93263da5. Developer CI on disposable API36, not an independently rerun LAB scenario.
- https://github.com/bmv2002qq-star/Glucopapa-V4-lite/actions/runs/48477005166/job/148914927428
- https://github.com/bmv2002qq-star/Glucopapa-V4-lite/actions/runs/48474337747/job/148906084487

Downloaded artifact 16367443917: actual SHA-256 4081bc61164d238d8616d087e191fbc24fd44fadf789f9eb8fcc8ec25034effe matches inventory, ZIP CRC clean; one file protected-capability.txt.

Observed sequence: baseline, M02/M03 transport and wrong caller PASS; WAITING_0 -> WAITING_1; duplicate and stale control PASS; READY_DRY_RUN; coordinator PID 3457; following disable-user sequence yields rehearsal_error=NullPointerException in same PID, not INVALID_SESSION. Python protected-capability-probe.py line 108 then reports coordinator stopped. Earlier run failed at same expected phase. Later same-signer replacement, cold session refusal and final baseline were NOT_RUN. Separate owner functional CORE and bound forms jobs succeeded on f10228d.

Expected: disabling a frozen peer invalidates that rehearsal in the original CORE process without facts or grants. Report INVALID_SESSION and demonstrate final empty journal, unchanged epoch/revision and zero grants; only then separately exercise replacement and cold-token rejection.

Developer action: preserve assertion, add sanitized Java stack frames (class/method/line; no token, owner or archive contents) at FixtureMealPicker.rehearsePair/onStart catch. Capture relevant system/CORE exception diagnostics during the disable transition. Trace provider call -> localPair -> livePair -> installedCapabilityPeer and client transport. Note installedCapabilityPeer already catches RuntimeException, and livePair compares non-null frozen records with possibly null observations; source inspection does not establish the NPE's actual origin. Do not convert all exceptions to PASS, suppress invalidation, assume cold restart proves same-process invalidation, or weaken trust checks. Rerun on fixed revision and inspect full sequence. If failure resides in instrumentation rather than candidate, classify HARNESS_ERROR with evidence.

No production modifications, no actual medical data or calculations. Readiness remains the developer's last confirmed 68/80. No duplicate CI until changed source/diagnostic or independently justified test.
