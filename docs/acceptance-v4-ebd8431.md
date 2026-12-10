# V4 delta ebd8431 — 2026-12-10

LAB workflow 48466326752; test source ebd8431b01681b4c70e7df810c36d3c915baad3d; LAB workflow revision 1adb97d5c68f9cfc1f3966befcbdbbe6d0a0e77c. Two jobs passed. Both artifacts physically downloaded, ZIP CRC clean, source.txt exact match, SHA-256 matched GitHub inventory.

- 16364047014: d68b82c298052db65dc2ecadad7427d1349c777495f845e0b034a400a79646b3; 22/22 offline preflight unittest cases OK. Synthetic inventories and mocks only. No actual owner APK update.
- 16364431016: b55cdd2371ddd7e40d24535c5b2429e38a269e0233c2d6ee73c4b337eb136147; API36 instrumentation result PASS and empty_only PASS. Existing V4 test checks base link and first correction receipt preservation, epoch change, expired-after-validation, stale, closed and old lookup refusals and empty-target restriction. Synthetic data and disposable signing key.

Scope: replay of existing V4 tests on independent LAB CI, not a separately authored numerical or functional oracle. Physical phone and final WORK candidate not tested. No closure of INT-09/10. Current V4 status remains 68/80 (85%). Continue latest delta only. No production source modification.
