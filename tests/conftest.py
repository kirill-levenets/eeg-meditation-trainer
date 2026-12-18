import os
import sys
import tempfile

# Tests pump frames themselves (EventLoop.idle loops): Kivy's 60 fps cap would sleep ~12 ms in each.
os.environ.setdefault("KCFG_GRAPHICS_MAXFPS", "0")

import pytest
from kivy import properties

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import APP, METRICS, SIGMOID

# Python-2-only methods that raise on every pos/size read; Kivy's 3.12 wheel leaks each caught exception's traceback.
for _cls in (properties.ObservableReferenceList, properties.ObservableList):
    if "__setslice__" in vars(_cls):
        delattr(_cls, "__setslice__")


def pytest_addoption(parser):
    parser.addoption("--run-slow", action="store_true", help="also run the tests marked slow (before every push)")


def pytest_configure(config):
    config.addinivalue_line("markers", "slow: long checks that run only with --run-slow")


_APP_FIXTURES = {"build_app", "fresh_app"}


def pytest_collection_modifyitems(config, items):
    # The tests on a built app run after all the others, in their own order: a built app owns process-wide state
    # while it lives (the device mode), and each one dropped slows every collection after it (tests/_app.py).
    items.sort(key=lambda item: bool(_APP_FIXTURES & set(getattr(item, "fixturenames", ()))))
    if config.getoption("--run-slow"):
        return
    skip = pytest.mark.skip(reason="slow: run with --run-slow")
    for item in items:
        if "slow" in item.keywords:
            item.add_marker(skip)


@pytest.fixture(autouse=True, scope="session")
def _temp_files_in_basetemp(tmp_path_factory):
    """Temp files a test leaves go to pytest's rotated basetemp."""
    saved = tempfile.tempdir
    tempfile.tempdir = str(tmp_path_factory.mktemp("tmp"))
    yield
    tempfile.tempdir = saved


@pytest.fixture(autouse=True, scope="session")
def _sounds_kept_in_basetemp(tmp_path_factory):
    """The run's AudioEngines keep their sounds in one folder of pytest's: generated once, and never in the app's."""
    APP.BUILT_IN_SOUNDS_DIR = str(tmp_path_factory.mktemp("sounds"))
    yield
    del APP.BUILT_IN_SOUNDS_DIR


@pytest.fixture
def build_app(tmp_path, monkeypatch):
    """build(seed): the real app on a temp DB (tests/_app.py). Imported here: a run that selects no test on a built
    app (a single file of engine tests) then never loads Kivy's window."""
    from tests._app import built_apps
    yield from built_apps(tmp_path, monkeypatch)


@pytest.fixture(scope="session")
def _shared_app(tmp_path_factory):
    from tests._app import shared_apps
    yield from shared_apps(tmp_path_factory.mktemp("shared_app"))


@pytest.fixture
def fresh_app(_shared_app):
    """The run's one built app (tests/_app.py SharedApp), idle on a new default profile."""
    yield _shared_app.fresh()
    _shared_app.rest()


@pytest.fixture
def phone():
    """A 360 dp wide phone screen to show a view on (tests/_views.py)."""
    from tests._views import phone_holder
    yield from phone_holder()


@pytest.fixture(autouse=True)
def _no_rows_of_earlier_lists():
    """Kivy caches unused list rows for every list of their class: the app builds one History list, a run many, and a
    row of an earlier test's list would carry a tree that is never shown again (ui-theme.md)."""
    views = sys.modules.get("kivy.uix.recycleview.views")  # not imported here: a run of engine tests loads no Kivy
    if views is not None:
        views._cached_views.clear()


@pytest.fixture(autouse=True)
def _english_help(monkeypatch):
    """Settings builds its help in the shell's language: every test sees the English one."""
    monkeypatch.setenv("LANGUAGE", "en")


@pytest.fixture(autouse=True)
def _restore_config():
    """A test that changes the global config (APP.USE_MOCK_DEVICE, a threshold) must not leave it to the next file."""
    saved = [(cfg, dict(vars(cfg))) for cfg in (APP, METRICS, SIGMOID)]
    yield
    for cfg, attrs in saved:
        for key in set(vars(cfg)) - set(attrs):
            delattr(cfg, key)
        for key, value in attrs.items():
            setattr(cfg, key, value)
