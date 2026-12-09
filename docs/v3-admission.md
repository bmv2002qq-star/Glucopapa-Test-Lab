# LAB 0.3 V3 admission — initial contract

The public repository intentionally does not contain private V3 source, private CI credentials, production signing keys, patient data or actual V3 APKs. No private checkout or installation is attempted. The manifest contract accepts only a synthetic-only disposable test declaration with an externally approved source commit and signing certificate pin. The values in unit tests are fabricated.

`python3 -m runner.v3_admission --manifest <approved-local-json> --expected-source <approved-commit> --expected-signer <approved-cert-sha256> --out <new-directory>`

Even a valid declaration remains BLOCKED for Android execution. It is not evidence of the actual APK identity or isolation. A separate authorized private environment must verify the APK bytes, actual signer, build provenance, absence of real profiles, and disposable emulator before any V3 smoke. COB/IOB numerical and integration tests remain NOT_RUN; no clinical validity or medication recommendation is implemented.

## Read-only local APK identity

Run only in an authorized private environment with Android SDK tools on PATH: `python3 -m runner.v3_apk_identity --apk <local-test-apk> --manifest <local-json> --expected-source <pin> --expected-signer <pin> --expected-package <pin> --out <new-directory>`. The checker requires a single verified signer, exact hash and package, and explicit application `testOnly=true`. It never installs or exports the APK. A static PASS still leaves V3 Android execution BLOCKED. Public tests use fabricated bytes and simulated tool output, not a private APK.

The separate `v3-sdk-contract.yml` builds only the public LAB preview and validates actual SDK output against the V3 admission parser, including negative identity checks. This fixture deliberately supplies fabricated V3 declaration metadata. A PASS is tool compatibility evidence, not V3 APK verification or product execution. Existing private QA artifacts need their own approved provenance and test-only assessment before use on API36.

The public launch fixture exercises identity admission, disposable device preflight, test-only installation, exact initial UI observation, restart, and package isolation with the public LAB APK only. Raw UI XML is not retained. It has a fixed package and activity and cannot execute private V3. The private V3 smoke still needs an authorized private runner and independently verified input; no V3 product PASS is inferred from the fixture.
