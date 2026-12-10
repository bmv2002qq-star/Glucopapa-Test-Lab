# M06 input corpus A partial — audited result, 2026-12-10

V4: f538673d531ab4c470286b4b509eef38cfbf7aa3
LAB: 1b74a095fded01b7b681e120da1686afeea6e6b7
Run: https://github.com/bmv2002qq-star/Glucopapa-Test-Lab/actions/runs/48464771205
Artifact: 16362779315
SHA-256: 38ea3f1644f6f73b95470642e28f82f14f8a00af92f1cd1092107b730330721d

The archive was downloaded, its actual SHA-256 matched the GitHub inventory, ZIP CRC verified, and the three JSON/JSONL members parsed. Manifest identifies the exact target and LAB revisions. Report contains 51 unique case IDs with PASS, matching the corresponding actual.jsonl observation and null numericResult. Six permissive refusal expectations observed four STALE/EXPIRED (version or digest), one UNKNOWN/MISSING (mixed missing and wrong unit) and one STALE/EXPIRED (mixed unknown and expired). No particular priority was asserted for mixed failures.

This is an integrity and report-consistency audit by the same LAB author, not a separate independent review of expected statuses. Corpus A remains PARTIAL: explicit numeric zero versus unavailable COB/IOB at the M06 port, durable UI result invalidation and independent review not demonstrated by this corpus. The separate Android fixture has prior passing evidence; it is not the same independent oracle. B, M06-03/06/08 and INT-08 remain blocked pending an approved complete numerical specification and independent numerical references. No clinical validation or dose output.

## Stop scope expansion

Current V4 readiness record: 68/80 for the personal technical build. No new criterion is closed by this corpus. V4's documented WORK build requires owner-held permanent keys and independently pinned certificate identities; no release was listed in the public GitHub releases endpoint at verification. Final candidate APK bytes were not supplied or inspected. Final WORK identity, update and recovery remain open. Do not substitute a QA-signed fixture, rerun already passing suites without material changes, or request private keys or real patient data.

The Windows launcher passed read-only extraction and local lifecycle tests, not an authenticated end-to-end UI dispatch. V3 actual private execution and stage 1.0 remain unaccepted. No product or main branch modification.
