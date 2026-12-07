"""What the Android manifest declares that Google Play reviews: the permissions and the version code."""
import configparser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _app() -> configparser.SectionProxy:
    parser = configparser.ConfigParser(interpolation=None)
    parser.read(ROOT / "buildozer.spec")
    return parser["app"]


def _permissions() -> dict[str, dict[str, str]]:
    """The spec's permissions as p4a reads them: a bare name, or `(name=…;attribute=…)`."""
    permissions = {}
    for item in (part.strip() for part in _app()["android.permissions"].split(",")):
        if item.startswith("("):
            attributes = dict(pair.split("=") for pair in item[1:-1].split(";"))
            permissions[attributes.pop("name").removeprefix("android.permission.")] = attributes
        else:
            permissions[item] = {}
    return permissions


def test_the_app_asks_for_no_location_and_no_all_files_access():
    # It reads already-paired headsets, never discovers, and exports through MediaStore.
    permissions = _permissions()
    assert not {"ACCESS_FINE_LOCATION", "ACCESS_COARSE_LOCATION", "MANAGE_EXTERNAL_STORAGE"} & permissions.keys()
    assert permissions["BLUETOOTH_SCAN"] == {"usesPermissionFlags": "neverForLocation"}


def test_legacy_permissions_stop_where_android_replaced_them():
    permissions = _permissions()
    assert permissions["BLUETOOTH"] == permissions["BLUETOOTH_ADMIN"] == {"maxSdkVersion": "30"}
    assert permissions["WRITE_EXTERNAL_STORAGE"] == permissions["READ_EXTERNAL_STORAGE"] == {"maxSdkVersion": "28"}


def test_the_app_targets_the_api_google_play_requires():
    # Play takes new apps and updates only at API 36 or above since 2026-08-31 (#23); the target changes Android's behaviour.
    assert int(_app()["android.api"]) >= 36


def test_the_version_code_rises_with_the_version():
    # Play, and Android over an installed APK, refuse a code lower than or equal to the one they have.
    major, minor, patch = (int(part) for part in _app()["version"].split("."))
    assert int(_app()["android.numeric_version"]) == 102_400_000 + major * 10_000 + minor * 100 + patch
