# LAB 0.3 V3 admission — initial contract

The public repository intentionally does not contain private V3 source, private CI credentials, production signing keys, patient data or actual V3 APKs. No private checkout or installation is attempted. The manifest contract accepts only a synthetic-only disposable test declaration with an externally approved source commit and signing certificate pin. The values in unit tests are fabricated.

`python3 -m runner.v3_admission --manifest <approved-local-json> --expected-source <approved-commit> --expected-signer <approved-cert-sha256> --out <new-directory>`

Even a valid declaration remains BLOCKED for Android execution. It is not evidence of the actual APK identity or isolation. A separate authorized private environment must verify the APK bytes, actual signer, build provenance, absence of real profiles, and disposable emulator before any V3 smoke. COB/IOB numerical and integration tests remain NOT_RUN; no clinical validity or medication recommendation is implemented.
