# Android release signing (CI)

GitHub release APKs are signed with **one fixed release keystore** so users can **update in place without losing data**.
A debug build is signed with an ephemeral per-machine key: Android refuses to install it over an APK signed with another key, and the uninstall it needs wipes the app-private database.

> **The keystore is the app's permanent identity: if you lose it you can never ship an update that installs over an existing install again.**
> Back it up (offline + password manager).
> Do not commit it.

## One-time setup

1. Generate the keystore (keep the file and passwords safe):

   ```bash
   keytool -genkeypair -v \
     -keystore eeg-release.keystore -alias eeg \
     -keyalg RSA -keysize 2048 -validity 10000
   ```

2. Set the four GitHub Actions secrets (run from the repo):

   ```bash
   base64 -w0 eeg-release.keystore | gh secret set ANDROID_KEYSTORE_BASE64
   gh secret set ANDROID_KEYSTORE_PASSWORD   # the keystore password
   gh secret set ANDROID_KEY_ALIAS           # eeg
   gh secret set ANDROID_KEY_PASSWORD        # the key password
   ```

The release workflow (`.github/workflows/release.yml`) decodes the keystore from `ANDROID_KEYSTORE_BASE64`, exports the `P4A_RELEASE_*` variables, and runs `./build_android.sh release` → a signed APK, attached to the GitHub release,
and `./build_android.sh play` → a signed Google Play bundle (AAB), uploaded as the run's `android-play-bundle` artifact.
Without the secrets it builds a debug APK and emits a warning (not update-safe).
`build_android.sh` signs a local release or play build the same way when the `P4A_RELEASE_*` variables are set, and says UNSIGNED when they are not.

## Notes

- `buildozer.spec` sets `android.release_artifact = apk` for GitHub/sideload; `./build_android.sh play` overrides it with `aab` for that build only.
  For a Google Play upload, use the bundle signed with the same keystore as the **upload key** (enroll in Play App Signing on first upload).
- Play refuses a bundle whose version code is not higher than one it has: raise `version` and `android.numeric_version` in `buildozer.spec` together (`tests/test_android_manifest.py` checks they agree).
- An installed debug-signed APK (a local debug build, or a CI build made without the secrets) can't be updated by a release-signed one: that one update still forces an uninstall.
  Every release-signed APK after it updates in place.
