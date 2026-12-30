[app]

# (str) Title of your application
title = EEG Meditation Trainer

# (str) Package name
package.name = eegmeditation

# (str) Package domain (needed for android/ios packaging)
package.domain = org.eeg

# (str) Source code where the main.py live
source.dir = .

# (list) Source files to include (let empty to include all the files)
source.include_exts = py,png,jpg,kv,atlas,wav,ttf,txt

# (list) Source files to exclude (let empty to not exclude anything)
source.exclude_exts =

# (list) List of directory to exclude (let empty to not exclude anything)
# build_venv_android: the venv build_android.sh runs buildozer from; dist, build: PyInstaller output (build_linux.sh)
source.exclude_dirs = tests,venv,.git,__pycache__,.buildozer,docs,tools,.claude,bin,build_venv_android,dist,build,android_hooks

# (list) List of exclusions using pattern matching
source.exclude_patterns = *.db,*.db-shm,*.db-wal,*.csv,*.pyc,*.eeg,*.ods,*.md,*.sh,*.bat,*.spec

# (str) Application versioning
version = 1.6.0

# (int) Android versionCode: 10 and 24, then the version as major*10000 + minor*100 + patch (1.5.0 -> 10500);
# p4a's default formula with the minimum API fixed at 24, so a p4a or minimum-API change can't lower it:
# Play refuses an upload whose code is lower than or equal to one it has. Raise it with version.
android.numeric_version = 102410600

# (str) Presplash of the application
presplash.filename = app/assets/icons/presplash.png

# (str) Icon of the application
icon.filename = app/assets/icons/icon_512.png

# (list) Application requirements
requirements = python3==3.11.5,hostpython3==3.11.5,kivy==2.3.1,pyjnius,android

# The session's foreground service is Java (android_src/), declared by p4a's --native-service below: p4a's own
# Python services always run in a process of their own, and a foreground service raises only the process hosting it.
# (list) Java source directories added to the build
android.add_src = android_src

# (str) Supported orientation (landscape, sensorLandscape, portrait, sensorPortrait, all)
orientation = portrait, landscape

# (bool) Indicate if the application should be fullscreen or not
fullscreen = 0

# (list) Permissions
# BLUETOOTH/BLUETOOTH_ADMIN: BT Classic on Android <12
# BLUETOOTH_CONNECT/BLUETOOTH_SCAN: BT on Android 12+; SCAN only for cancelDiscovery(): the app reads paired devices
# and never discovers, so it needs no location permission on any Android version
# WRITE/READ_EXTERNAL_STORAGE: exports to the shared Documents before Android 10 (not working yet, #204); MediaStore
# needs none from 10
android.permissions = (name=android.permission.BLUETOOTH;maxSdkVersion=30),(name=android.permission.BLUETOOTH_ADMIN;maxSdkVersion=30),BLUETOOTH_CONNECT,(name=android.permission.BLUETOOTH_SCAN;usesPermissionFlags=neverForLocation),(name=android.permission.WRITE_EXTERNAL_STORAGE;maxSdkVersion=28),(name=android.permission.READ_EXTERNAL_STORAGE;maxSdkVersion=28),WAKE_LOCK,FOREGROUND_SERVICE,FOREGROUND_SERVICE_MEDIA_PLAYBACK,POST_NOTIFICATIONS,REQUEST_IGNORE_BATTERY_OPTIMIZATIONS

# (int) Target Android API
android.api = 36

# (bool) Skip SDK updates: buildozer 1.6.0 renames build-tools "38.0.0-rc1" to "38.0.0rc1", which sdkmanager can't find;
# build_android.sh installs the build-tools and the target platform through Buildozer's sdkmanager
android.skip_update = True

# (int) Minimum API your APK / AAB will support.
android.minapi = 24

# (str) Android NDK version to use
android.ndk = 28c

# (int) Android NDK API to use
android.ndk_api = 24

# (str) The Android arch to build for
# arm64-v8a only: cuts APK nearly in half (~18MB vs ~36MB)
# armeabi-v7a is for old 32-bit devices (pre-2017); remove if not needed
android.archs = arm64-v8a

# (str) Release artifact for `buildozer android release`.
# apk = a single signed APK for GitHub/sideload distribution (buildozer default is aab).
# Switch to aab when building for the Google Play upload.
android.release_artifact = apk

# (bool) Enable AndroidX support
android.enable_androidx = True

# (str) python-for-android branch to use
# Pinned to a develop commit: the latest release (v2026.05.09) fails default builds (p4a#3364, fixed on develop).
p4a.branch = develop
p4a.commit = 699e62353398b08aaa18eb6695b6cc49c4628f69

# (str) python-for-android hook module: fixes p4a's rendered manifest and activity theme before Gradle
p4a.hook = android_hooks/p4a_hook.py

# (str) Bootstrap to use for android builds
p4a.bootstrap = sdl2

# (str) Extra arguments to p4a: a native service is declared without android:process, so it runs in the app's process
p4a.extra_args = --native-service=org.eeg.eegmeditation.SessionForegroundService


[buildozer]

# (int) Log level (0 = error only, 1 = info, 2 = debug (with command output))
log_level = 2

# (int) Display warning if buildozer is run as root (0 = False, is the default)
warn_on_root = 1
