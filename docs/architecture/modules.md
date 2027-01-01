# Module map

What each module holds, by subsystem.
Add a new module here in the change that adds it.

- `app/eeg/`
  — `neurosky_stream.py` (the real headset's reader), `bt_links.py` (its links: Android, Linux, Windows RFCOMM and a serial path), `thinkgear.py` (the protocol), `band_spec.py` (the 8 bands and 5 groups:
  key, name, Hz range, in protocol order), `mock_stream_v2.py` (mock headset), `buffer.py` (rolling buffers). → [eeg-bluetooth](eeg-bluetooth.md)
- `app/metrics/`
  — `engine.py` `MetricsEngine` (meditation, shamatha, distraction/sinking ported from the original Vernihor app, subtle distraction;
  `ENGINE_VERSION` stamped on sessions), `custom_formula.py` (AST-parsed user formulas, `avg(expr, N)`), `formula_slots.py` (the three Settings formulas:
  evaluators, names, their session record), `series_names.py` (the built-in metrics' names and the metrics lines' default labels), `mind_state.py` `MindState` (the states a tick is put in), `noise_detector.py`. → [metrics-scoring](metrics-scoring.md)
- `app/session/` — `manager.py` `SessionManager` (Start/Pause/Resume/Stop, accrual), `scoring.py` `GoalAccrual`, `session_program.py` (timed segments), `timer_state.py`, `what_if.py` (threshold recompute), `level_bands.py` (the time in each 10-point band), `session_config.py` `SessionConfig` (what a Start read), `session_events.py` (what a running session tells the screen);
  `session_set.py` `SessionSet` (a set's numbers).
  `session_run.py` `SessionRun` (one Start: its phase and per-run state), `recorder.py` `SessionRecorder` (the running session's checkpoints).
  `app/session/running_session.py` `RunningSession` (the app's `_session`) — the parts a session runs on, what it is scored on and saved as, and its run's runner thread.
  `app/session/program_run.py` `ProgramRun` — the running program: segment stepping on the session's runner, its live-graph lines.
  `live_mirror.py` `LiveMirror` (the live graphs' data, kept by the runner through a screen lock; `LiveGraphs.load_mirror` reloads from its snapshot).
  Nothing in `app/session/` imports Kivy or `app.ui` at import time, directly or through its imports (`tests/test_session_package.py`): a session's screen work goes out as events.
  `app/ui/program_settings.py` `ProgramSettings` — what the next Start runs: a timer or a program.
  `app/ui/program_editing.py` `ProgramEditing` — Settings → Programs' edits, on a program's page.
  `app/ui/formula_settings.py` `FormulaSettings` — Settings → Custom formulas.
  `app/ui/session_settings.py` `SessionSettings` — Settings as a Start reads them (`read`: the config) and an ending frees them. → [session](session.md), [programs](programs.md), [metrics-scoring](metrics-scoring.md)
- `app/audio_feedback/noise.py` — `AudioEngine`: below and reward feedback channels, bell/chime/warble, timer gong; `MediaPlayer` on Android;
  `players.py` (the platform's players, audio focus), `one_shot.py` `OneShot` (a one-shot's player slot), `sounds.py` (the built-in sounds, kept on file).
  `app/ui/sound_sources.py` `SoundSources` — which sounds a session and Settings' Tests play, a missing file warned about. → [audio](audio.md)
- `app/storage/` — `database.py` (SQLite, migrations, write lock), `labels.py` `LabelStore` (session labels), `session_sets.py` `SetStore` (sets), `programs.py` `ProgramStore` (programs), `damaged.py` (what the user typed, read past its damage),
  `file_names.py` (what a file the app writes is called), `backup.py`, `fileops.py`, `android_saf.py`, `android_share.py` (Documents, the share sheet), `sessions_zip.py`.
  `app/settings/registry.py` — per-user scalar settings; `app/ui/user_settings.py` `UserSettings` — their one change path, a continuous input's settle, load and save.
  `app/ui/backup_flow.py` `BackupFlow` — Settings → Data backup. → [storage](storage.md)
- `app/ui/app_manager.py` — `EEGMeditationApp`: the composition root (screens, flows, their wiring), the active profile (`_activate_user`), settings load/save, the app's lifecycle.
  `app/ui/session_controls.py` `SessionControls` — the Session screen's controls (Start and its headset scan, Cancel, Retry, Pause, Stop, the marker), the threshold in force, the order of the app's part of each session event.
  `app/ui/app_context.py` — `AppContext`: what every flow reaches the app through (`_make_context`). → [app-platform](app-platform.md#flows-and-the-app-context)
  `app/ui/profiles.py` — `ProfileGate` (the blocking profile picker), `Profiles` (Settings → Profile). → [app-platform](app-platform.md#user-gate-and-profiles)
  `app/ui/startup.py` — the startup profile (`resolve_startup_user`), the theme, text size and line colours the UI is built in; `app/ui/toast.py` — the toast, with Undo or without.
  `app/ui/navigation.py` `Navigation` — which screen shows (a tab, `ctx.switch_screen`) and the back key's way back. → [app-platform](app-platform.md#android-back-button)
  `app/ui/audio_metric.py` `AudioMetric` — the profile's choice of the metric that drives the sound, its Settings controls, their lock while a session is scored on it. → [metrics-scoring](metrics-scoring.md#scoring)
- `app/ui/theme.py` — palette `C`/`F`/`S`, the themed label and text input, text fitting, contrast;
  `app/ui/widgets/` — its widgets: `styled_button.py`, `popups.py` (popups, file chooser, modal card), `folds.py`, `accordion.py`, `label_picker.py`, `scroll_jump.py`, `bottom_nav.py`, `rows.py`, `profile_badge.py`,
  `check_box.py`, `choice_toggle.py`, `table.py`, `tip.py` (a tip's bubble and its layer), legends, overlays;
  `band_totals.py` (a session's band power table), `program_graphic.py` (a program's bars), `user_picker.py` (the profile picker's form);
  `app/ui/formatting.py` — durations and counts as text.
  `app/ui/hooks.py` — `Hook`/`wire()`: the handlers the app plugs into a widget. → [ui-theme](ui-theme.md)
- `app/ui/raw_eeg_screen.py` — `ScrollableGraphWidget`, the one time-series graph class, built from a `GraphKind` (`graph_kinds.py`: the app's own);
  `graph_scale.py` (its y axes, Kivy-free); `graph_set.py` `GraphSet` (the app's six graphs: zoom groups, line width, buttons);
  `graph_series.py` `GraphSeries` (the series picker, each graph's saved selection), `line_colours.py` (the scored line's gradient), `graph_runs.py` (the run fold, Kivy-free);
  `graph_gestures.py` (its touch), `graph_glyphs.py` (its buttons), `graph_scroll.py` `GraphAwareScrollView` (a page of graphs), `graph_fullscreen.py` `GraphFullscreen` (one graph on the whole screen), `touch_utils.py`, `render_stats.py`. → [graphs](graphs.md)
- `app/session/bt_wait.py` `BtWait` (the BT wait at a session's start: connect, first data, give up),
  `session_watch.py` `SessionWatch` (each tick's checks)
  · `app/ui/headset.py` `Headset` (which headset: a profile's own, found by its one scan path; its name; Settings → Device)
  · `app/ui/power_exemption.py` `PowerExemption` (what may close a locked session: battery optimisation, the maker's power manager;
  the first Start's alert and Settings → Device's row → [app-platform](app-platform.md#background-running-android))
  · `app/ui/live_session.py` (its parts in `session_sections/`: header, live graphs, stats strip, control bar with the picker beside Start, end card, connection overlay),
  `shown_session.py` `ShownSession` (the session the screen shows, the screen's part of every session event), `tips.py` `Tips` (which tip shows when),
  `program_screen.py` (a program's page; its segment dialog in `program_sections/`) → [programs](programs.md);
  `settings_screen.py` (its folds, each a section in `settings_sections/`), `help_screen.py` `HelpScreen` (the topics' list and pages; `help_texts.py` reads them), `device_labels.py` → [live-session-and-settings](live-session-and-settings.md);
  `history_screen.py` (its parts in `history_sections/`; `swipe_rows.py` there is the list whose rows slide aside), `period_totals.py`, `history_flow.py` `HistoryFlow` (what is done with its rows), `row_curves.py` `RowCurves` (reads the rows' curves), `labels_flow.py` `LabelsFlow` (label filter, list), `sets_flow.py` `SetsFlow` (sets) → [history](history.md);
  `diary_screen.py` (session detail; its parts in `detail_sections/`), `session_detail_flow.py` `SessionDetailFlow` (opens and loads it),
  `share_flow.py` `ShareFlow` (sessions out of the app as files), `share_dialog.py`, `session_file.py` (what such a file holds) → [session-detail](session-detail.md);
  `session_labels.py` → [session](session.md)
- `app/crash_handler.py`, `app/logger.py`, `app/android_jni.py`, `app/ui/kivy_providers.py` (the Kivy providers the app picks itself),
  `app/keep_awake.py` `KeepAwake` (a session's wake lock, screen-on flag and foreground service) → [app-platform](app-platform.md)
- `android_src/` — `SessionForegroundService` (Java), the session's foreground service, in the app's own process; its start/stop state is `ServiceStartState`, tested with `javac` (`tests/test_service_start_state.py`).
  `SystemBars` keeps the app between the system bars.
  `android_hooks/p4a_hook.py` — fixes to p4a's rendered manifest and theme.
  `tools/` — BT diagnostics (`bt_test.py`, `ble_battery_scan.py`); `tools/video/` — the demo videos and screenshots ([VIDEO](../../tools/VIDEO.md)).
