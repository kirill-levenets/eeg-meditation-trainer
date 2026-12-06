#!/usr/bin/env bash
# ============================================================
#  EEG Meditation Trainer - Android Build Script
#  Run on a Linux machine with Python 3.10-3.12, JDK 17
#  Produces in bin/: *-debug.apk (debug), *-release.apk (release: GitHub/sideload),
#  *-release.aab (play: the Google Play bundle); release and play are signed with the
#  P4A_RELEASE_* keystore when set (docs/ANDROID_SIGNING.md)
# ============================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="${SCRIPT_DIR}/build_venv_android"
BUILD_TYPE="${1:-debug}"
case "$BUILD_TYPE" in
    debug|release|play) ;;
    *) echo "Usage: $0 [debug|release|play]"; exit 1 ;;
esac

echo "=== EEG Meditation Trainer - Android Build (${BUILD_TYPE}) ==="
echo

# --- Check Python ---
PYTHON=""
for candidate in python3.12 python3.11 python3.10 python3; do
    if command -v "$candidate" &>/dev/null; then
        PYTHON="$candidate"
        break
    fi
done

if [ -z "$PYTHON" ]; then
    echo "ERROR: Python 3.10+ not found. Install python3 first."
    exit 1
fi

PY_VERSION=$("$PYTHON" -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
echo "Using Python ${PY_VERSION} (${PYTHON})"

# --- Check Java ---
if ! command -v java &>/dev/null; then
    echo "ERROR: Java not found. Install JDK 17:"
    echo "  sudo apt-get install -y openjdk-17-jdk"
    exit 1
fi

JAVA_VERSION=$(java -version 2>&1 | head -1)
echo "Using Java: ${JAVA_VERSION}"

# --- Check system deps ---
# Commands of the packages below; the libtool package gives libtoolize (the libtool command is libtool-bin's).
MISSING_DEPS=()
for cmd in git zip unzip autoconf libtoolize cmake; do
    if ! command -v "$cmd" &>/dev/null; then
        MISSING_DEPS+=("$cmd")
    fi
done

if [ ${#MISSING_DEPS[@]} -gt 0 ]; then
    echo
    echo "ERROR: Missing commands: ${MISSING_DEPS[*]}"
    echo "Install with:"
    echo "  sudo apt-get install -y build-essential git zip unzip autoconf libtool \\"
    echo "      pkg-config zlib1g-dev libncurses5-dev libncursesw5-dev cmake \\"
    echo "      libffi-dev libssl-dev automake openjdk-17-jdk"
    exit 1
fi

# --- Create venv ---
if [ ! -d "$VENV_DIR" ]; then
    echo "Creating virtual environment..."
    "$PYTHON" -m venv "$VENV_DIR"
fi

echo "Activating virtual environment..."
# shellcheck disable=SC1091
source "${VENV_DIR}/bin/activate"

echo "Installing buildozer and dependencies..."
pip install --upgrade pip
pip install buildozer==1.6.0  # it pins its own cython (<3.0); p4a builds Kivy with its own

# --- Android SDK packages ---
# buildozer.spec skips Buildozer's SDK update: Buildozer 1.6.0 asks sdkmanager for release-candidate build-tools under a
# name that doesn't exist. The build-tools and the target platform go in here, through Buildozer's own sdkmanager.
SDK_DIR="${HOME}/.buildozer/android/platform/android-sdk"
SDKMANAGER="${SDK_DIR}/tools/bin/sdkmanager"
BUILD_TOOLS="37.0.0"  # the newest stable build-tools when the spec moved to API 36
API=$(sed -n 's/^android\.api *= *//p' "${SCRIPT_DIR}/buildozer.spec")
if [ ! -x "$SDKMANAGER" ]; then
    echo "Downloading the Android SDK: Buildozer stops at its build-tools check until the packages below are in"
    buildozer android update || true
    [ -x "$SDKMANAGER" ] || { echo "ERROR: Buildozer did not download the Android SDK (see above)"; exit 1; }
fi
if [ ! -d "${SDK_DIR}/build-tools/${BUILD_TOOLS}" ] || [ ! -d "${SDK_DIR}/platforms/android-${API}" ] \
        || [ ! -d "${SDK_DIR}/platform-tools" ]; then
    yes | "$SDKMANAGER" --sdk_root="$SDK_DIR" --licenses > /dev/null || true  # yes ends on SIGPIPE
    "$SDKMANAGER" --sdk_root="$SDK_DIR" "platform-tools" "build-tools;${BUILD_TOOLS}" "platforms;android-${API}"
fi

echo
echo "=== Building Android (${BUILD_TYPE}) ==="
echo
echo "NOTE: First build downloads Android SDK/NDK (~1.5 GB) and takes 15-30 min."
echo

case "$BUILD_TYPE" in
    release) buildozer android release ;;
    play) APP_ANDROID_RELEASE_ARTIFACT=aab buildozer android release ;;  # the spec's release artifact stays the APK
    *) buildozer android debug ;;
esac || {
    echo
    echo "BUILD FAILED - check errors above"
    echo "Try: buildozer android clean && $0 ${BUILD_TYPE}"
    exit 1
}

echo
echo "=== Build complete! ==="
echo

EXT=apk
[ "$BUILD_TYPE" = "play" ] && EXT=aab
ARTIFACT=$(find "${SCRIPT_DIR}/bin" -name "*.${EXT}" -type f -printf '%T@ %p\n' 2>/dev/null | sort -n | tail -1 | cut -d' ' -f2-)
if [ -n "$ARTIFACT" ]; then
    echo "Built: ${ARTIFACT} ($(du -h "$ARTIFACT" | cut -f1))"
    [ "$EXT" = "apk" ] && echo "Install on a device: adb install -r ${ARTIFACT}"
else
    echo "No .${EXT} found in bin/"
fi

# Buildozer signs only when all four are set, and otherwise writes an unsigned file under the same name.
if [ "$BUILD_TYPE" != "debug" ] && { [ -z "${P4A_RELEASE_KEYSTORE:-}" ] || [ -z "${P4A_RELEASE_KEYSTORE_PASSWD:-}" ] \
        || [ -z "${P4A_RELEASE_KEYALIAS:-}" ] || [ -z "${P4A_RELEASE_KEYALIAS_PASSWD:-}" ]; }; then
    echo
    echo "UNSIGNED: set the P4A_RELEASE_* variables to sign with the release keystore (docs/ANDROID_SIGNING.md)."
fi
