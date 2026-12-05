# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

EEG Meditation Trainer — a Python/Kivy application for Shamatha meditation training using EEG neurofeedback from NeuroSky MindWave Mobile 2.
Targets Android (via Buildozer), Linux, macOS and Windows (via PyInstaller) desktops.

## Commands

```bash
# Run application
python main.py

# Run with a serial device (mindwave-splitter)
python main.py --serial /tmp/mindwave_b

# Run all tests but the slow ones
python -m pytest tests/ -v

# Run all tests with the slow ones: before every push
python -m pytest tests/ --run-slow

# Run one file (or one test: file.py::Class::test_name)
python -m pytest tests/test_engine.py -v

# Build Linux executable
./build_linux.sh              # output: dist/EEG_Meditation_Trainer/

# Build Android APK
./build_android.sh            # debug build
./build_android.sh release    # release build

# Build Windows executable (on Windows)
build_windows.bat

# CI: build one platform (workflow dispatch)
gh workflow run release.yml -f platform=windows   # or linux, macos, android, all
```

Dropping an Android `requirements` entry does not remove it from local builds: p4a keeps reusing the installed package and the dist.
Clean both as [app-platform.md](docs/architecture/app-platform.md#build-and-ci) describes.
CI builds start clean.

## Architecture

**Entry point:** `main.py` → instantiates `EEGMeditationApp` (Kivy app with ScreenManager).

**Data flow:** EEG stream → MetricsEngine → SessionManager → UI screens + Database

How each subsystem works and why lives in [`docs/architecture/`](docs/architecture/README.md), one file per subsystem.
Read it before changing that subsystem.

### Module map

- `app/eeg/`
  — `neurosky_stream.py` (the real headset's reader), `bt_links.py` (its links: Android, Linux, Windows RFCOMM and a serial path), `thinkgear.py` (the protocol), `band_spec.py` (the 8 bands and 5 groups:
  key, name, Hz range, in protocol order), `mock_stream_v2.py` (mock headset), `buffer.py` (rolling buffers). → [eeg-bluetooth](docs/architecture/eeg-bluetooth.md)
- `app/metrics/`
  — `engine.py` `MetricsEngine` (meditation, shamatha, distraction/sinking ported from the original Vernihor app, subtle distraction;
  `ENGINE_VERSION` stamped on sessions), `custom_formula.py` (AST-parsed user formulas, `avg(expr, N)`), `formula_slots.py` (the three Settings formulas:
  evaluators, names, their session record), `series_names.py` (the metrics lines' default labels), `noise_detector.py`. → [metrics-scoring](docs/architecture/metrics-scoring.md)
- `app/session/` — `manager.py` `SessionManager` (Start/Pause/Resume/Stop, accrual), `scoring.py` `GoalAccrual`, `session_program.py` (timed segments), `timer_state.py`, `what_if.py` (threshold recompute), `level_bands.py` (the time in each 10-point band), `session_config.py` `SessionConfig` (what a Start read), `session_events.py` (what a running session tells the screen);
  `session_set.py` `SessionSet` (a set's numbers).
  `session_run.py` `SessionRun` (one Start: its phase and per-run state), `recorder.py` `SessionRecorder` (the running session's checkpoints).
  `app/session/running_session.py` `RunningSession` (the app's `_session`) — the parts a session runs on (manager, recorder, engine, its own formula lines, program run, timer, watch, BT wait, wake lock), what it is scored on and saved as, and its run's runner thread.
  `app/session/program_run.py` `ProgramRun` — the running program: segment stepping on the session's runner, its live-graph lines.
  `live_mirror.py` `LiveMirror` (the live graphs' data, kept by the runner through a screen lock; `LiveGraphs.load_mirror` reloads from its snapshot).
  Nothing in `app/session/` imports Kivy or `app.ui` at import time, directly or through its imports (`tests/test_session_package.py`): a session's screen work goes out as events.
  `app/ui/program_settings.py` `ProgramSettings` — Settings → Timer: mode, the edited program, saved programs.
  `app/ui/formula_settings.py` `FormulaSettings` — Settings → Custom Formula.
  `app/ui/session_settings.py` `SessionSettings` — Settings as a Start reads them (`read`: the config) and an ending frees them. → [session](docs/architecture/session.md), [programs](docs/architecture/programs.md), [metrics-scoring](docs/architecture/metrics-scoring.md)
- `app/audio_feedback/noise.py` — `AudioEngine`: below and reward feedback channels, bell/chime/warble, timer gong; `MediaPlayer` on Android;
  `players.py` (the platform's players, audio focus), `one_shot.py` `OneShot` (a one-shot's player slot), `sounds.py` (the built-in sounds, kept on file).
  `app/ui/sound_sources.py` `SoundSources` — which sounds a session and Settings' Tests play, a missing file warned about. → [audio](docs/architecture/audio.md)
- `app/storage/` — `database.py` (SQLite, migrations, write lock), `labels.py` `LabelStore` (session labels), `session_sets.py` `SetStore` (sets), `backup.py`, `fileops.py`, `android_saf.py`, `android_share.py`, `csv_export.py`.
  `app/settings/registry.py` — per-user scalar settings; `app/ui/user_settings.py` `UserSettings` — their one change path, a continuous input's settle, load and save.
  `app/ui/backup_flow.py` `BackupFlow` — Settings → Data Backup. → [storage](docs/architecture/storage.md)
- `app/ui/app_manager.py` — `EEGMeditationApp`: the composition root (screens, flows, their wiring), the active profile (`_activate_user`), settings load/save, the app's lifecycle.
  `app/ui/session_controls.py` `SessionControls` — the Session screen's controls (Start and its headset scan, Cancel, Retry, Pause, Stop, the marker), the threshold in force, the order of the app's part of each session event.
  `app/ui/app_context.py` — `AppContext`: what every flow reaches the app through (`_make_context`). → [app-platform](docs/architecture/app-platform.md#flows-and-the-app-context)
  `app/ui/profiles.py` — `ProfileGate` (the blocking profile picker), `Profiles` (Settings → Profile). → [app-platform](docs/architecture/app-platform.md#user-gate-and-profiles)
  `app/ui/startup.py` — the startup profile (`resolve_startup_user`), the theme, text size and line colours the UI is built in; `app/ui/toast.py` — the toast.
  `app/ui/navigation.py` `Navigation` — which screen shows (a tab, `ctx.switch_screen`) and the back key's way back. → [app-platform](docs/architecture/app-platform.md#android-back-button)
  `app/ui/audio_metric.py` `AudioMetric` — the profile's choice of the metric that drives the sound, its Settings controls, their lock while a session is scored on it. → [metrics-scoring](docs/architecture/metrics-scoring.md#scoring)
- `app/ui/theme.py` — palette `C`/`F`/`S`, the themed label and text input, text fitting, contrast;
  `app/ui/widgets/` — the widgets built on it: `styled_button.py`, `popups.py` (popups, file chooser, in-screen modal card), `folds.py`, `accordion.py`, `label_picker.py`, `scroll_jump.py`, `bottom_nav.py`, `rows.py`, `profile_badge.py`, legends, overlays;
  `app/ui/formatting.py` — durations and counts as text.
  `app/ui/hooks.py` — `Hook`/`wire()`: the handlers the app plugs into a widget. → [ui-theme](docs/architecture/ui-theme.md)
- `app/ui/raw_eeg_screen.py` — `ScrollableGraphWidget`, the one time-series graph class, built from a `GraphKind` (`graph_kinds.py`: the app's three); `graph_set.py` `GraphSet` (the app's six graphs: zoom groups, line width, corner buttons);
  `graph_series.py` `GraphSeries` (the series picker, each graph's saved selection), `line_colours.py` (the scored line's gradient), `graph_runs.py` (the run fold, Kivy-free);
  `graph_gestures.py` (its touch), `graph_glyphs.py` (its corner buttons), `graph_scroll.py` `GraphAwareScrollView` (a page of graphs), `touch_utils.py`, `render_stats.py`. → [graphs](docs/architecture/graphs.md)
- `app/session/bt_wait.py` `BtWait` (the BT wait at a session's start: connect, first data, give up),
  `session_watch.py` `SessionWatch` (each tick's checks: recording limit, headset link, stale data, battery, line noise)
  · `app/ui/headset.py` `Headset` (which headset: a profile's own, found by its one scan path; its name; Settings → Device)
  · `app/ui/power_exemption.py` `PowerExemption` (what may close a locked session: battery optimisation, the maker's power manager;
  the first-start alert and Settings → Device's row → [app-platform](docs/architecture/app-platform.md#background-running-android))
  · `app/ui/live_session.py` (its parts in `session_sections/`: header, live graphs, stats strip, control bar with the duration picker, end card, connection overlay),
  `shown_session.py` `ShownSession` (the session the screen shows: its graphs' mirror, its end card, the screen's part of every session event and of a resume),
  `settings_screen.py` (its folds, each a section in `settings_sections/`), `device_labels.py` → [live-session-and-settings](docs/architecture/live-session-and-settings.md);
  `history_screen.py` (its parts in `history_sections/`: charts, chart area, session list), `period_totals.py`, `history_flow.py` `HistoryFlow` (what the app does with History's rows), `labels_flow.py` `LabelsFlow` (the label filter and list), `sets_flow.py` `SetsFlow` (sets) → [history](docs/architecture/history.md);
  `diary_screen.py` (session detail; its parts in `detail_sections/`: stats, band power, time at levels, notes or a set's sessions, labels, graphs, the export dialog), `session_detail_flow.py` `SessionDetailFlow` (opens and loads it) → [session-detail](docs/architecture/session-detail.md);
  `session_labels.py` → [session](docs/architecture/session.md)
- `app/crash_handler.py`, `app/logger.py`, `app/android_jni.py`, `app/ui/kivy_providers.py` (the Kivy providers the app picks itself),
  `app/keep_awake.py` `KeepAwake` (a session's wake lock, screen-on flag and foreground service) → [app-platform](docs/architecture/app-platform.md)
- `android_src/` — `SessionForegroundService` (Java), the session's foreground service, in the app's own process; its start/stop state is `ServiceStartState`, tested with `javac` (`tests/test_service_start_state.py`).
  `tools/` — BT diagnostics (`bt_test.py`, `ble_battery_scan.py`).

**Configuration:** All tunable parameters (sigmoid curves, thresholds, update frequency, audio settings) are in `app/config.py` as dataclass-style config objects (`SIGMOID`, `METRICS`, `APP`).
The tick runs at 2 Hz (`UPDATE_FREQUENCY = 0.5`); a graph holds up to `GRAPH_POINTS_MAX` points (3 h).

## Invariants

Each rule exists because breaking it caused a real defect.
The linked file explains the mechanism.

### Threads and concurrency

- **At most one Bluetooth reader thread.**
  The MindWave serves one RFCOMM channel and a connected socket nobody drains stalls it until the headset is power-cycled.
  `NeuroSkyStream.start()` returns a bool and refuses while a previous reader is alive; `stop()` closes the socket before joining. → [eeg-bluetooth](docs/architecture/eeg-bluetooth.md)
- **The Bluetooth link is always to the selected headset**:
  `NeuroSkyStream.set_device` to another address closes it (the link outlives sessions), and `Headset.on_select` refuses a switch while a session runs.
  The selected headset is the active profile's own or none (`Headset.load`);
  a profile's headset is found by `Headset.scan`, whose result does nothing once the profile, its headset or mode changed or a session started;
  only Start opens Settings → Device to pick. → [eeg-bluetooth](docs/architecture/eeg-bluetooth.md#connection)
- **One writer: the run's runner** (`RunningSession`, `app/session/running_session.py`): from Start's `start_running()` to the run's ending, only its runner thread writes the session's state.
  The main thread sends commands (`toggle_pause`, `stop`, `discard`, `abort`, `mark`, `set_threshold`, `set_formula`, `set_shown`); the runner hands what the screen must do back as events (`session_events.py`; `SessionControls.on_event`, the screen's through `ShownSession.show`), for that run only (`on_main_for`).
  Without a runner of its own run (before its start, after its end, a stuck one's run ended) a command runs where it is sent.
  `stop`, `discard` and `abort` wait for the runner to take them (`discard`, `abort` and the exit's `stop` to finish them too), and one it doesn't take within 1 s runs where it was sent, and its run, ended, keeps the late runner from acting (`_outlived`). → [session](docs/architecture/session.md#state-machine-and-tick)
- **A session start is one run** (`SessionRun`, `app/session/session_run.py`, `RunningSession.run`): its phase and per-run state, from the Start to its ending;
  each command and queued callback carries the run it was for and does nothing for another, and every ending claims its run first (`run.mark_ended()`), so one ending wins.
  A BT-wait exit ends its run before it stops the stream; every ending undoes the start's setup on the main thread (`SessionControls._undo()`: the session's `undo_setup`, then the screen's). → [eeg-bluetooth](docs/architecture/eeg-bluetooth.md)
- **No Kivy on the runner**: UI goes through the main thread.
  **No `AudioEngine.stop()`, `MediaPlayer.release()`/`stop()` on the runner**: they deadlock against the main Looper paused during screen lock.
  Every ending silences with `AudioEngine.mute()` (setVolume only), saves, then hands the players' teardown to the main thread (`RunningSession._deliver`, which plays the session's sound after the app's part of each event); a timer's gong rings last.
  **No SoundLoader off the main thread on Android**: SDL holds its mixer lock while the app is paused and the call keeps the GIL, so a tick's alert froze the app;
  alerts are MediaPlayers (`OneShot.play`). → [audio](docs/architecture/audio.md)
- **Every runtime DB write goes through `DatabaseManager._write()`** (one transaction under `_write_lock`): the connection is shared with the runner (`check_same_thread=False`).
  The connection is the `_conn` property; after `mark_shutting_down()` it is a null connection that swallows writes, so late access is a no-op, never a crash or a reopen. → [storage](docs/architecture/storage.md)
- Long work runs off the main thread (DB reads are safe there: WAL + shared connection); the loading overlay animates via `Clock` and can't paint otherwise.

### Sessions

- **A session reaches the DB only through `SessionRecorder.checkpoint`** (`app/session/recorder.py`, `RunningSession.recorder`):
  the row and the buffered ticks in one transaction, at the 60 s flush, on leaving the app, at backup and at the final save. → [session](docs/architecture/session.md#persistence)
- **Every ending saves through one path**: `RunningSession._finish` on the writer (mute, `persist`, the `Ended` event) + `SessionControls._finish_ui` (main thread).
  There is no discard path; a confirm that arrives after the session ended writes nothing.
  A check that ends it (stale data, the recording limit, the timer) saves it on the runner at once, so a locked phone's session is saved before the unlock;
  every queued finish runs only for its own run. → [session](docs/architecture/session.md#persistence)
- While a session runs or connects (`RunningSession.live()`), anything that would break it is refused through `SessionControls.refused(doing)`:
  profile switch, Restore, the scored metric (`AudioMetric.scoring_locked`), a running program's threshold,
  Settings › Audio's Test, the device mode and a headset switch (`Headset`: any pick on Mock Data). → [metrics-scoring](docs/architecture/metrics-scoring.md#scoring)
- The Session screen shows one profile's session (`ShownSession`, `app/ui/shown_session.py`, the app's `_shown`; its `owner` set at Start):
  picking another profile drops it through `ShownSession.drop`; re-picking the shown one (allowed mid-session) resets nothing.
  Every end-card close goes through `ShownSession.close`. → [live-session-and-settings](docs/architecture/live-session-and-settings.md#session-screen)
- **A session runs on its config** (`SessionConfig`, `app/session/session_config.py`, taken by `RunningSession.prepare` at Start): it reads no setting while it runs (`tests/test_session_config.py`).
  A change allowed mid-session reaches its state only as an explicit call: the threshold (`SessionControls.put_threshold_in_force`; the manager owns it), an edited formula line (`SessionAccess.set_formula`) and the live graph's shown lines (`set_shown`);
  the alert toggles are the audio engine's and apply at once. → [session](docs/architecture/session.md#state-machine-and-tick)
- **A session is scored on the metric that drives the feedback sound** (`RunningSession.drive_key()`, `app/session/running_session.py`, the app's `_session`; the rule is `scoring.sound_metric`).
  The Settings threshold takes effect only through `SessionControls.put_threshold_in_force` (the slider and profile load go through `SessionControls.apply_threshold`);
  while idle the threshold in force is the next Start's (`SessionControls.show_next_threshold`, run with the program's idle series);
  the threshold has one owner, `SessionManager` (`threshold`, the base; a tick's `score_target`): the sound, the engine and the SHAMATHA pill read it per tick, never a copy. → [metrics-scoring](docs/architecture/metrics-scoring.md#scoring)
- `ProgramRun.audio_key` is transient and never written to the stored `audio_metric`;
  `PROGRAM_FORMULA_KEYS` are never persisted to `graph_series_*` or the baseline audio metric, nor a program's series set (live or a session detail's) as the profile's selection.
  A program's set on the live graph, and its mark, have two writers, the running program (`ProgramRun.begin`) and the idle derivation (`ProgramSettings.refresh_live_series`, `GraphSeries.apply_saved`),
  which does nothing while a session runs or connects and runs again after every ending and editor change: no snapshot is restored.
  A program runs, and is replayed, on `runnable_plan`: a custom formula that doesn't compile gets no line and its segments use Shamatha.
  A leaked program key, or one nothing computes, reads as 0 → constant max noise. → [programs](docs/architecture/programs.md)

### Audio

- Pause/Resume use `AudioEngine.pause()`/`resume()`, never `stop()`/`start()`: `stop()` tears down the prepared player set and Resume came back silent.
  `set_reward` must be called after `prepare_feedback`. → [audio](docs/architecture/audio.md)

### Kivy UI

- **Never hide interactive content with `height=0`/`opacity=0`/`disabled=True`**: a disabled widget consumes taps on whatever it overlaps.
  Detach it (`RevealBox`, or `clear_widgets()`/`add_widget()`).
  Enforced by `tests/test_touch_regression.py`. → [ui-theme](docs/architecture/ui-theme.md)
- A disabled `Label` draws `disabled_color`, not `color` — set both.
- **Font sizes come from `theme.F`** (a role, or `F.px(n)`), never `dp()`/`sp()`: a size from `F` carries its base as a colour carries its role, so a Text size change reaches every themed widget as it is shown.
  A box that holds text follows it:
  a multi-line label uses `fit_height_to_text`, a row beside it `fit_row_to_text`, a `StyledButton` fits its own sides to its text, a box sized for text takes `F.box(n)` and re-reads it in an `F.add_listener`;
  text in a box that can't grow takes `F.capped(size)`.
  `tests/test_text_size.py` enforces these at the largest size, at 1 and at the phone's 2.75 px per dp. → [ui-theme](docs/architecture/ui-theme.md)
- **Colours carry their theme role.**
  Read them from `C.X` (a `list()` copy freezes the colour); canvas code uses `ThemedColor` / `C.resolve()` and registers palette-dependent redraws with `C.add_listener`.
  Labels, text inputs, popups and file choosers come from `theme.py` (`ThemedLabel`, `ThemedTextInput`) and `widgets/popups.py` (`ThemedPopup`, `ThemedFileChooser`);
  `tests/test_theme_switch.py` and `tests/test_modal_style.py` fail on direct Kivy imports. → [ui-theme](docs/architecture/ui-theme.md#navigation-and-theme)
- Decorative strokes (press ring, graph glyphs, borders) contrast with the surface they are drawn on (`C.TEXT`), not the element's fill; text on a fill uses `readable_fg(fill)`.
  Check all four themes.
- Roboto in this build has no arrows or geometric triangles (`→`, `↑↓`, `▶` render as tofu): use `›`, `»`, or MDI `Icons` font markup; `tests/test_help.py` checks the help files against the font.
- Kivy holds a lambda strongly (`Clock.schedule_once`: until it runs; `bind`: as long as the object it is bound on) and a bound method weakly:
  hand a method to anything that outlives the widget (the Clock, `Window`, a global cache), or the widget lives as long as that.
  Anything Kivy caches globally (RecycleView rows) holds its owner by `weakref`. → [history](docs/architecture/history.md#session-list)
- A ScrollView whose content changes while the user may be scrolling needs `_StableScrollView`'s bounds override;
  scroll programmatically with `scroll_jump.rest_at`, never by assigning `scroll_y` alone. → [history](docs/architecture/history.md#session-list)
- Graph touch hit-tests are in window coordinates (`to_window`); `GraphAwareScrollView` delivers touches in the graph's parent frame.
  A Kivy `Mesh` is capped at 65535 indices — split at `_MESH_MAX_QUADS`.
  `size_hint`/`size` are live `ReferenceListProperty`s — `list()` copy before overriding. → [graphs](docs/architecture/graphs.md)

### Android and platform

- **Every app file copy goes through `fileops.copy_file_atomic`**, never `shutil.copy2`:
  copying the SELinux label raises EACCES on the phone's Python 3.11 after the bytes are written. → [storage](docs/architecture/storage.md#backup-and-restore)
- SQLite never opens a file on `/sdcard` or a `content://` URI: back up into an internal temp file (`online_backup_to_tempfile`) and stream it through the Storage Access Framework. → [storage](docs/architecture/storage.md#backup-and-restore)
- On Android a file the user picks comes through the Storage Access Framework (`android_saf.open_document`), never Kivy's file browser: an app can't list `/data` (its `~`) or shared storage by path.
  A file the app keeps is copied in by `android_saf.import_document`. → [storage](docs/architecture/storage.md#backup-and-restore)
- A Python `str` passed to an overloaded Java method crosses pyjnius as `android_jni.java_string(text)`. → [app-platform](docs/architecture/app-platform.md#android-access)
- `on_pause()` always returns `True` (returning `False` stops the app).
- Kivy's Linux clipboard is SDL2 (its in-app dummy the last resort) with no cut buffer, set by `kivy_providers.clipboard_without_commands()` before any text input:
  its xclip/xsel probe waits with no timeout and hung the app at startup; `tests/test_linux_clipboard.py`. → [app-platform](docs/architecture/app-platform.md#linux-clipboard)
- Never `except (PermissionError, OSError): pass`: surface it through `report_soft_error` (or `crash_handler.queue_pre_app_error` before the app exists).

### Users and settings

- **The app is never usable without an active user**: `build()` gates on `resolve_startup_user(db)`; per-user handlers use `_require_user(action)`; every profile pick goes through `_activate_user(uid)`.
  A silent user-gate return or an ignored bool DB write fails `tests/test_silent_failure_guardrail.py` unless marked `# silent-ok: <reason>`. → [app-platform](docs/architecture/app-platform.md#user-gate-and-profiles)
- Scalar per-user settings are `Setting` descriptors in `app/settings/registry.py`, each defined by what holds or changes it (its `settings()`);
  `SettingsStore.load` always applies a value (stored or default), so no profile inherits another's.
  Add a new scalar setting as a descriptor, not a hand-written save/load.
  A setting the store holds (`get=None`, the one copy while its profile is active) changes only through `UserSettings.change(key, value)` (`ctx.change_setting`): hold, apply, persist;
  one its widget holds is persisted through `UserSettings.changed(key)` (`ctx.setting_changed`), never a save of every setting. → [storage](docs/architecture/storage.md#per-user-settings)

### Shared paths — reuse, don't add a second

A widget's handler from the app:
a `Hook` on its class, plugged in with `wire()` and called when used, never read as a value before it is wired (`tests/test_hooks.py`; never a new `set_*_callback`)
· a flow's access to the app `AppContext` (never one callable per service)
· Session delete `HistoryFlow.delete_sessions(ids)`
· notes `HistoryFlow.save_notes`, labels `LabelsFlow` / `db.labels`
· confirm `popups.confirm_popup` (`ctx.confirm`), several choices `choice_popup`
· save under a unique name, and delete a saved formula or program `settings_sections.common.SavedNames`
· whether a formula can run `custom_formula.compile_formula`
· a saved session's formula lines `formula_slots.session_formulas`
· a saved session's program `session_program.recorded_plan`
· a saved formula into a slot `FormulaSettings.assign_saved`
· message `make_message_popup` / `_info_popup`
· list picker `make_scroll_popup`
· sound source picker `settings_sections.common.open_source_picker`, a sound's with its Custom file `open_sound_picker`
· sound file `open_audio_file_chooser`
· Cancel/Close `cancel_button()`
· toast `_toast`
· modal surface `paint_panel`
· screen background `fill_background`
· fold button `folds.FoldChevron`
· a switch between views `widgets.choice_toggle.ChoiceToggle`
· a long list's jump to its top or end `widgets.scroll_jump.ScrollJump`
· a screen's top row with the profile's badge `profile_badge.top_row` / `title_row`
· label height `fit_height_to_text`, a message set later `message_label`, text placed in its box `text_fills_box`, wrapped at its width `text_wraps_at_width`
· label width `fit_width_to_text`, text cut to a width `theme.fit_to_width`
· row height `fit_row_to_text`
· text width `theme.text_width`
· count with its noun `formatting.format_count`
· a colour that must read on a surface `theme.with_contrast`
· inline rename `rows.RenameRow`
· a session's stats rows `rows.StatRows`
· debounced change `UserSettings.after_settle`
· session titles and stats lines `app/ui/session_labels.py`
· scoring `scoring.GoalAccrual`
· a one-shot sound `OneShot` (the engine's slots), a built-in sound's file `KeptSounds.path`
· graph glyphs `GraphSet.wire_glyphs`
· headset names `Headset.name()` / `device_labels.py`, its label and status line `Headset.show_selected`
· a profile's headset `Headset.load` / `Headset.scan`, the paired devices `Headset.find_paired`
· the Android check `android_jni.on_android()`, the app's Activity `android_jni.activity()`
· legends `LegendBar`
· file copy `copy_file_atomic`, a file the app writes `write_file_atomic`, a file exported to Documents `android_share.move_to_documents`
· temp removal `discard_file`
· in tests, a timer's or glide's wait `KIVY_CLOCK.advance` / `run`, a layout's `settle()`, what a theme change must reach `on_window`, the app `fresh_app` (the run's one, on a new profile) or `build_app(seed)` (its own), a flow on `stub_context()`, a session by `tests/_app.py`'s helpers:
  never `__new__` → [app-platform](docs/architecture/app-platform.md#tests).

## Documentation Rules

**All documentation files must stay in sync with code changes.**
When modifying features, UI, commands, architecture, or build process, update the relevant docs in the same commit or PR:

- `CLAUDE.md` — Commands, module map, invariants, shared paths.
  Loaded into every Claude Code session together with `~/.claude/CLAUDE.md` (150k-character combined cap), so keep it under 30k characters (tested): a new rule gets one line here and its explanation in the subsystem's architecture file.
- `docs/architecture/*.md` — How each subsystem works and why ([index](docs/architecture/README.md)).
  Update the subsystem's file when its design changes.
  Describe the current design; what it used to do and dated measurements belong in the commit message or `CHANGELOG.md`, unless they explain a constraint that still holds.
- `readme.md` — English README: features, project structure, build instructions, setup.
  Update when adding user-visible features or changing platforms/dependencies.
- `readme_ua.md` — Ukrainian README: mirror all `readme.md` changes in Ukrainian.
- `docs/USER_MANUAL.md` — English user manual.
  Update when UI flow, screens, or settings change.
- `docs/USER_MANUAL_UA.md` — Ukrainian user manual: mirror English manual changes.
- `app/assets/help/help_en.txt` — In-app help content (English).
  Update when features, connection flow, or settings change.
- `app/assets/help/help_ua.txt` — In-app help content (Ukrainian, shown for a Ukrainian Android or desktop locale): mirror English help changes, on-screen labels in English as the app shows them.
- `CHANGELOG.md` — Release history in Keep a Changelog format.
  Add entries under `[Unreleased]` as you commit; promote to a new version section when tagging.
- `IMPROVEMENTS.md` — Roadmap.
  Mark items as completed when implemented; add new ideas as they emerge.
- `pyproject.toml` — Ruff config.
  Run `ruff check app/ tests/ main.py` before every commit; all checks must pass.
  An import kept inside a function in `app/` (Android-only, platform-only, a cycle) says why on its line, `# noqa: PLC0415 - reason`, never through a file-wide ignore.
  A function past the limits (5 parameters, 50 statements, complexity 15) is split, or says why on its `def` line (`# noqa: PLR0913 - reason`).

**Tracked `.md` files are one sentence per line**, so an edit diffs as the sentences it changed: a sentence over ~240 characters breaks at its clauses (`;`, `:`, an em dash), never in a table or code block.
`tests/test_docs_format.py` fails on a prose line over 400 characters → [app-platform](docs/architecture/app-platform.md#tests).
PR and issue bodies are the opposite: GitHub renders their single newlines as line breaks, so a paragraph stays on one line there.
