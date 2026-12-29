# Architecture

How each subsystem works and why.
[CLAUDE.md](../../CLAUDE.md) holds the commands, the folders and the rules in one line each; read the file for a subsystem before changing it, and update it in the same commit as the change.

| File | Covers | Main code |
|---|---|---|
| [modules.md](modules.md) | What each module holds, by subsystem | all of `app/` |
| [shared-paths.md](shared-paths.md) | What to reuse for each recurring need: popups, buttons, text fitting, file copies, test helpers | all of `app/`, `tests/_app.py` |
| [eeg-bluetooth.md](eeg-bluetooth.md) | EEG sources, the NeuroSky link, each profile's headset and the scan that finds it, the single-reader lifecycle, the BT wait at session start, BT throughput and render stats, diagnostic tools | `app/eeg/`, `app/ui/headset.py`, `app/session/bt_wait.py`, `app/session/session_watch.py`, `app/session/running_session.py` (the wait on the runner), `app/ui/render_stats.py`, `tools/` |
| [metrics-scoring.md](metrics-scoring.md) | Metrics engine and its formulas, custom formulas, the scored metric (#51), the threshold in force (#83) | `app/metrics/`, `app/session/scoring.py`, `app/session/manager.py` |
| [session.md](session.md) | Session state machine, the runner (its one writer), session names and labels, checkpoints (#30), the session ending path, timer, screen lock | `app/session/manager.py`, `app/session/session_run.py`, `app/session/timer_state.py`, `app/session/running_session.py`, `app/ui/session_controls.py`, `app/ui/session_labels.py`, `android_src/` |
| [programs.md](programs.md) | Programs: model, storage, live series, the picker beside Start, a program's page, per-segment feedback | `app/session/session_program.py`, `app/session/program_run.py`, `app/storage/programs.py`, `app/ui/program_settings.py`, `app/ui/program_editing.py`, `app/ui/program_screen.py`, `app/ui/session_sections/start_picker.py` |
| [audio.md](audio.md) | Audio engine: below/reward channels, cues, timer gong, MediaPlayer threading | `app/audio_feedback/` |
| [storage.md](storage.md) | SQLite, write lock, DB paths and migrations, per-user settings registry, backup/restore and SAF, exports to shared storage | `app/storage/`, `app/settings/registry.py` |
| [ui-theme.md](ui-theme.md) | Navigation, theme system and colour roles, shared widgets, modals | `app/ui/theme.py`, `app/ui/widgets/` |
| [ui-design.md](ui-design.md) | UI design rules: the principles, the rules a screen change follows and their checks, how a UI review judges a screen | `app/ui/` |
| [graphs.md](graphs.md) | `ScrollableGraphWidget`: fit, threshold steps, drawing cost, the run fold, touch routing, glyphs, fullscreen | `app/ui/raw_eeg_screen.py`, `app/ui/graph_runs.py`, `app/ui/graph_gestures.py`, `app/ui/graph_glyphs.py`, `app/ui/graph_scroll.py`, `app/ui/touch_utils.py` |
| [live-session-and-settings.md](live-session-and-settings.md) | Session screen, Settings screen, first run | `app/ui/live_session.py`, `app/ui/shown_session.py`, `app/ui/session_controls.py`, `app/ui/settings_screen.py` |
| [history.md](history.md) | History screen: charts, totals, RecycleView list, select mode | `app/ui/history_screen.py`, `app/ui/history_sections/`, `app/ui/period_totals.py`, `app/ui/history_flow.py` |
| [session-detail.md](session-detail.md) | Session detail: stats, notes, graphs, what-if threshold (#50), band breakdown, loading; sharing sessions as files (#201) | `app/ui/diary_screen.py`, `app/ui/detail_sections/`, `app/session/what_if.py`, `app/ui/widgets/what_if.py`, `app/ui/widgets/band_totals.py`, `app/ui/session_detail_flow.py`, `app/ui/share_flow.py`, `app/ui/session_file.py` |
| [app-platform.md](app-platform.md) | Flows and the app context, user gate and profiles, Android back button, Android access (`android_jni`), crash handler, Linux clipboard, perf logging, test setup and guardrails, build/CI, background running (what may close a locked session) | `app/ui/app_manager.py`, `app/ui/app_context.py`, `app/ui/profiles.py`, `app/crash_handler.py`, `app/logger.py`, `app/android_jni.py`, `app/keep_awake.py`, `app/ui/kivy_providers.py`, `app/ui/power_exemption.py`, `android_src/`, `tests/conftest.py`, `tests/test_silent_failure_guardrail.py`, `tests/test_linux_clipboard.py`, build scripts, `buildozer.spec`, `eeg_meditation.spec`, `.github/workflows/release.yml` |
