# CLAUDE.md

EEG Meditation Trainer: a Python/Kivy app for Shamatha meditation with EEG neurofeedback from a NeuroSky MindWave Mobile 2.
It runs on Android (Buildozer), Linux, macOS and Windows (PyInstaller).

## Commands

```bash
# Set up
python3 -m venv venv && source venv/bin/activate && pip install -r requirements_dev.txt

# Run; with a serial device (mindwave-splitter)
python main.py
python main.py --serial /tmp/mindwave_b

# Test: all but the slow ones; all, before every push; one file (or file.py::Class::test_name)
python -m pytest tests/ -v
python -m pytest tests/ --run-slow
python -m pytest tests/test_engine.py -v

# Lint, before every commit
ruff check app/ tests/ main.py

# Build
./build_linux.sh        # dist/EEG_Meditation_Trainer/
./build_android.sh      # debug APK; release: release APK; play: Google Play AAB
build_windows.bat       # on Windows
gh workflow run release.yml -f platform=windows   # CI: or linux, macos, android, all
```

## Structure

`main.py` starts `EEGMeditationApp` (`app/ui/app_manager.py`).
Data flow: EEG stream → `MetricsEngine` → `SessionManager` → screens and database.

| Code | Holds | How it works and why |
|---|---|---|
| `app/eeg/` | the headset's reader, its links and protocol, the mock headset | [eeg-bluetooth](docs/architecture/eeg-bluetooth.md) |
| `app/metrics/` | the metrics engine, custom formulas | [metrics-scoring](docs/architecture/metrics-scoring.md) |
| `app/session/` | a running session: its state, runner thread, programs, scoring, recording | [session](docs/architecture/session.md), [programs](docs/architecture/programs.md) |
| `app/audio_feedback/` | the feedback sound, alerts, the timer's gong | [audio](docs/architecture/audio.md) |
| `app/storage/`, `app/settings/` | SQLite, backup, exports, per-user settings | [storage](docs/architecture/storage.md) |
| `app/ui/` | the app, its flows and screens (`*_sections/`: a screen's parts) | [app-platform](docs/architecture/app-platform.md), [live-session-and-settings](docs/architecture/live-session-and-settings.md), [history](docs/architecture/history.md), [session-detail](docs/architecture/session-detail.md) |
| `app/ui/theme.py`, `app/ui/widgets/` | palette, sizes, shared widgets | [ui-theme](docs/architecture/ui-theme.md), [ui-design](docs/architecture/ui-design.md) |
| `app/ui/raw_eeg_screen.py`, `app/ui/graph_*.py` | the graphs | [graphs](docs/architecture/graphs.md) |
| `app/config.py` | tunable parameters: `SIGMOID`, `METRICS`, `APP` | |
| `android_src/`, `android_hooks/` | the foreground service (Java), fixes to p4a's output | [app-platform](docs/architecture/app-platform.md) |
| `tests/`, `tools/` | the test suite; Bluetooth diagnostics, demo videos | [app-platform](docs/architecture/app-platform.md#tests), [VIDEO](tools/VIDEO.md) |

- Find a module in the [module map](docs/architecture/modules.md).
- Read a subsystem's file before changing it: the [index](docs/architecture/README.md) says which file covers which code, the build included.
- Before writing a helper, widget, popup, button, file operation or test helper, look in [shared paths](docs/architecture/shared-paths.md): what is there is reused, never added a second time.

## Invariants

The subsystem's file explains each rule.

### Threads

- At most one Bluetooth reader thread: `NeuroSkyStream.start()` refuses while another is alive, `stop()` closes the socket before joining.
- The Bluetooth link is always to the selected headset: the active profile's own, or none.
- From `start_running()` to the run's ending only its runner thread writes the session's state (`RunningSession`): the main thread sends it commands and gets events back.
- A `stop`, `discard` or `abort` the runner doesn't take within 1 s runs where it was sent.
- A Start is one run (`SessionRun`): a command or callback of another run does nothing, and an ending claims its run first (`run.mark_ended()`).
- The runner never touches Kivy, `AudioEngine.stop()` or `MediaPlayer.stop()`/`release()`: an ending mutes, saves, then leaves the teardown to the main thread.
- No SoundLoader off the main thread on Android: alerts are MediaPlayers (`OneShot.play`).
- Every runtime DB write goes through `DatabaseManager._write()`.
- Long work runs off the main thread, or the loading overlay can't paint.

### Sessions

- `app/session/` imports neither Kivy nor `app.ui`: a session's screen work goes out as events.
- A session reaches the DB only through `SessionRecorder.checkpoint`.
- Every ending saves through `RunningSession._finish`, then `SessionControls._finish_ui` on the main thread.
- While a session runs or connects, what would break it is refused through `SessionControls.refused(doing)`. → [metrics-scoring](docs/architecture/metrics-scoring.md#scoring)
- A session runs on the `SessionConfig` taken at Start and reads no setting; a change allowed mid-session reaches it as an explicit call.
- It is scored on the metric that drives the sound (`RunningSession.drive_key()`).
- A demo is one run's choice (`SessionConfig.demo`), never a setting, and its row's `is_demo` keeps it out of History's charts and totals. → [eeg-bluetooth](docs/architecture/eeg-bluetooth.md#connection)
- The threshold in force has one owner, `SessionManager`: the sound, the engine and the Shamatha pill read it there on every tick.
- The Settings threshold takes effect only through `SessionControls.put_threshold_in_force`; a program's segments set their own targets. → [metrics-scoring](docs/architecture/metrics-scoring.md#scoring)
- The Session screen shows one profile's session: `ShownSession.drop` drops it, `ShownSession.close` closes its end card.
- A program's own keys (`ProgramRun.audio_key`, `PROGRAM_FORMULA_KEYS`) are never saved as the profile's choice.
- A program runs, and is replayed, on `runnable_plan`.
- Pause and Resume use `AudioEngine.pause()`/`resume()`, never `stop()`/`start()`.
- `set_reward` comes after `prepare_feedback`.

### Kivy UI

- Never hide interactive content with `height=0`, `opacity=0` or `disabled=True`, which still takes taps: detach it (`RevealBox`).
- Font sizes come from `theme.F`, never `dp()`/`sp()`, and a box that holds text follows them.
- Colours come from `C.X` and keep their role: no `list()` copy; canvas code uses `ThemedColor` or `C.resolve()` with `C.add_listener`.
- Labels, inputs, popups and file choosers come from `theme.py` and `widgets/popups.py`, never straight from Kivy.
- Text on a fill uses `readable_fg(fill)`.
- A ring, glyph or border contrasts with the surface it is drawn on.
- Colours are checked in all four themes.
- A disabled `Label` draws `disabled_color`: set it with `color`.
- A screen follows the [design rules](docs/architecture/ui-design.md).
- Roboto has no arrows or triangles: use `›`, `»` or the `Icons` font.
- Give the Clock, `Window` or a global cache a bound method, never a lambda, which keeps the widget alive.
- A row Kivy caches holds its owner by `weakref`.
- A ScrollView whose content changes while it may be scrolled needs `scroll_jump.StableScrollView`.
- Scroll from code with `scroll_jump.rest_at`, never `scroll_y` alone.
- Graph touch hit-tests are in window coordinates (`to_window`).
- A `Mesh` is split at `_MESH_MAX_QUADS`.
- Copy `size` and `size_hint` with `list()` before overriding them.

### Android and platform

- Files are copied with `fileops.copy_file_atomic`, never `shutil.copy2`.
- SQLite never opens a file on `/sdcard` or a `content://` URI: go through an internal temp file and the Storage Access Framework.
- A file the user picks on Android comes through `android_saf`, never Kivy's file browser.
- A `str` for an overloaded Java method goes through `android_jni.java_string(text)`.
- `on_pause()` always returns `True`.
- `kivy_providers.clipboard_without_commands()` runs before any text input is built.
- Never `except (PermissionError, OSError): pass`: use `report_soft_error`, or `crash_handler.queue_pre_app_error` before the app exists.

### Users and settings

- The app is never usable without an active user: a per-user handler starts with `_require_user(action)`, and every profile pick goes through `_activate_user(uid)`.
- A silent return without a user, or an ignored result of a DB write, needs `# silent-ok: <reason>`.
- A scalar per-user setting is a `Setting` descriptor in `app/settings/registry.py`, changed through `UserSettings.change(key, value)`, or `changed(key)` when its widget holds it.

### Tests

- Objects are built by their real constructor, never `__new__`.
- A Kivy timer or glide is moved with `KIVY_CLOCK`, not waited for.
- A test that waits for a real runner's ticks uses `fast_ticks`.

## Documentation

Update the docs in the same commit as the change:

- `docs/architecture/`: the subsystem's file, the module map, the shared paths. They describe the current design; history goes to the commit message or `CHANGELOG.md`, unless it explains a constraint that still holds.
- `CLAUDE.md`: structure and rules only, one line per rule; the explanation goes to the subsystem's file.
- `readme.md` and `readme_ua.md`: features, platforms, setup, project structure, build.
- `docs/USER_MANUAL.md` and `docs/USER_MANUAL_UA.md`, `app/assets/help/help_en.txt` and `help_ua.txt`: screens, flows and settings; the Ukrainian help keeps on-screen labels in English.
- `CHANGELOG.md`: an entry under `[Unreleased]`, moved to a version section when tagging.

The website (`site/`, `site/ua/`) changes only when a release is built: a push to master that touches it publishes it.

Conventions:

- Tracked `.md` files have one sentence per line, one over ~240 characters broken at its clauses.
- In PR and issue bodies a paragraph stays on one line.
- An import inside a function in `app/` says why on its line (`# noqa: PLC0415 - reason`), never through a file-wide ignore.
- A function past ruff's size limits is split, or says why on its `def` line (`# noqa: PLR0913 - reason`).
