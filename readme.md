# EEG Meditation Trainer

Cross-platform application for training Shamatha meditation with EEG neurofeedback from a NeuroSky MindWave Mobile 2.
Built with Python/Kivy for Android (10 and newer), Linux, Windows and macOS.

**Android 7.0 to 9:** the app installs there but isn't tested, and for now saving or sending a session and exporting formulas fail ([#204](https://github.com/kirill-levenets/eeg-meditation-trainer/issues/204)).

**Website:** [kirill-levenets.github.io/eeg-meditation-trainer](https://kirill-levenets.github.io/eeg-meditation-trainer/): what the app does, a six-minute video tour of it, and the downloads.

<a href="https://kirill-levenets.github.io/eeg-meditation-trainer/"><img src="site/img/session-dark-blue.webp" width="280" alt="A live session: the score line above the dashed threshold line, the Shamatha badge at the top."></a>

Inspired by the [EEG meditation research and Vernihor formula](https://scriptures.ru/yoga/eeg_voprosy_i_otvety.htm) from scriptures.ru.

## Features

- **Real-time EEG visualization** — a scrollable graph with the Y-axis up to 200, horizontal grid lines every 20 and vertical ones on the time axis, live value labels, and elapsed and wall-clock time on the X-axis;
  a solid threshold line, its value on it, steps where the threshold changed (a moved slider, a program's segments), live and in History.
- **EEG signal view** — to check the headset: the last 2 seconds of its 512 Hz signal, and the frequency bands, 5 or 8 of them, on a logarithmic axis.
- **Tips and in-app help** — a new profile gets tips on the Session screen, one at a time, each beside the control it is about; the help is a list of topics, each on its own page.
- **Graphs that say what they show** — each has a title, and History's charts name their scale.
- **Scrollable graphs** — drag to scroll, pinch (Android) or mouse wheel (desktop) to zoom, and one screen's scores and band power zoom together;
  one tap fits the whole session (the Session screen's as it grows), another opens a graph full screen;
  a graph's buttons sit in a strip over it, its margins take only what its labels need, and time labels read hours past an hour.
- **Meditation scoring** — the Vernihor shamatha formula ([below](#shamatha-formula)), matched against the original Windows app (MSE ~28);
  Distraction and Sinking ported from the original Vernihor app (alpha-gated, shamatha-modulated; Sinking also gamma-damped);
  Subtle distraction (short-window variance with a warm-up guard); NeuroSky's own eSense Attention and Meditation.
- **State classification** — Stable focus, Subtle distraction, Distraction, Sinking, Neutral, each explained in the in-app help.
- **Session markers** — **Mark** puts a vertical marker on all graphs; markers are saved with the session, shown on its graphs in History and a column of its shared file.
- **Multi-channel audio** — a below-threshold feedback sound (Off, Rain, Tone, or your own wav/mp3/ogg/flac/m4a file) whose volume log-scales with the scored metric;
  a reward sound that fades in above the threshold (Off, Rain, Tone, Crickets — a soft chirp about every 10 s — or a file);
  a tingsha bell for sinking, a chime for subtle distraction and a warble for a lost connection.
  Settings → Audio picks the sounds; Settings → Threshold and metric picks the metric that drives the feedback and reward sounds:
  Shamatha, NeuroSky meditation, NeuroSky attention or a custom formula's slot (1/2/3; an invalid slot falls back to Shamatha).
- **Scoring against the threshold in force** — moving the threshold during a session moves the feedback sound, the time above the threshold, the longest streak and the on-target badge (Shamatha or On target) together, once the slider stays put for half a second;
  every recorded tick stores the metric it was scored on, its value and the threshold in force (also in a shared session's file), and the session cards list the thresholds in order ("70 › 85").
- **Meditation timer** — 1-120 min or none, countdown, auto-stop, and an end sound (default bell or your own file) with a test button.
  The button next to Start says what it runs ("Timer, 20 min", or "Program, 25 min" with its name) and opens the one place to pick it: lengths from 5 min to 2 h, no limit, any length on a slider, or a program.
- **Programs** — a program splits a session into timed segments, for example 5 minutes easy, then 15 minutes harder.
  Each segment has its own metric (Shamatha, Meditation, NeuroSky attention, NeuroSky meditation or a saved custom formula), target, sound while it runs (the usual one, Rain, Tone or a file) and sound when it ends (Chime or Warble).
  The program's total duration runs the session timer; at each boundary the segment's end sound plays and the target, scored metric and feedback sound switch, also with the screen locked.
  The live graph shows each segment's formula and marks the one in training; a stepped threshold line follows the targets live and in History, which keeps the program each session ran.
  Settings → Programs lists them, up to 20 a profile; each has a page to rename it, edit and reorder its segments, copy it or delete it with an Undo, and every edit is kept as it is made.
- **NeuroSky MindWave Mobile 2** — Bluetooth Classic RFCOMM on Android (pyjnius) and Linux (Python socket), the headset's COM port on Windows (pyserial), or a serial device given with `--serial`;
  a ThinkGear parser (8 band powers, attention, meditation, signal quality, 512 Hz raw wave) on a background reader thread that reconnects after a read error.
  At Start the app waits for the connection and the first data and shows its status;
  Settings → Device lists the paired headsets, marks the one in use and the connected one, and lets you name each.
- **Settings panel** — accordion sections in groups, what is changed most often first:
  Practice (Threshold and metric, 20-180; Programs; Audio; Custom formulas), Headset (Device), Appearance (Display, with the theme), Profile and data (User profile; Data backup), Help, with Developer tools in a debug build;
  preset buttons under the sliders; settings are saved per profile.
  The help shows in Ukrainian on a phone set to Ukrainian, English otherwise.
  Display holds the text size (Normal / Large / Larger), the scored line's colours (mono or one of six gradients), line width and, on a desktop, screen rotation and the marker hotkey.
- **Custom formula engine** — 3 named slots, each with a name, an expression, Apply, Save and a status line;
  an expression is Python-style over band powers, combined, normalized and sqrt-relative bands, computed metrics, math functions and windowed `avg(expr, N)`, AST-parsed against a whitelist;
  a formula library per profile; any slot can drive the audio; all 3 share one Y-axis (scale 200);
  the graph's series picker has a "Choose…" button per slot to assign a library formula without opening Settings.
- **Session detail** — notes, labels and mood (notes and mood saved as you leave the session), rename, delete and share;
  a whole-session band power table, the time the score spent in each 10-point band, and tabbed graphs (Metrics / EEG signal / Band power) with markers and the threshold line;
  a Try another threshold slider (one per segment for a program) recalculates time above threshold and the longest streak, view only.
  A session is named after its start time and headset; rename and delete are in its detail, and a swipe on its History row deletes it too.
- **Full signal storage** — raw bands, computed metrics, native NeuroSky values and markers, per tick, in SQLite with automatic schema migration; a running session is saved every minute.
- **Share a session** — as one CSV file: what it was on top (profile, date, length, metric, threshold, mood, labels, notes, the last three only if you want), then the full recorded data, with a column per custom formula;
  on Android sent to any app through the share menu and kept in `Documents/EEGMeditation/`, on desktop saved to a folder you pick; a set, or several sessions from History's select mode, go as one ZIP.
- **Demo session** — one session on a simulated signal, to try the app without a headset: marked DEMO on its graphs and left out of History's charts and totals;
  NeuroSky-compatible band powers from a state machine (relaxed, focused, drowsy, distracted, deep calm) with smooth transitions, a 512 Hz synthesized raw waveform and eSense values.
- **User profiles** — sessions, settings, formulas and headset per profile; the last profile opens at start, and the app can't be used without one;
  every screen shows the active profile's first letter in a circle of its own colour, and a tap on it opens the profiles.
- **Session guards** — Start needs a profile and, with no headset selected, scans the paired ones first; every ending (Stop, timer, lost signal) saves the session.
- **Navigation** — 3-tab bottom navigation (Session / History / Settings) with Material Design icons.
- **First run** — create a profile or pick an existing one, so a restored database doesn't lose history;
  a single paired MindWave is then selected automatically, with several Start opens Settings → Device to pick one, and with none it offers a demo session.
- **Existing-user picker** — the first-run popup and Settings → User profile share one form: pick an existing profile or type a new name;
  a duplicate name offers "Use existing" or "Change name" inline (the DB enforces unique names).
- **Session end summary** — an end card with the stats and a notes field, which can also delete the session after a confirmation.
- **History view** — a calendar heatmap (GitHub-style, by average shamatha) or a 14-day bar chart (each profile keeps its choice);
  arrows or a sideways swipe page it back in time, as far as the first session, and a tap on the dates returns to today;
  tap a day in either to filter the session list.
- **Session labels** — each profile's own labels, several per session, set from a session's detail or on many sessions at once in Select mode;
  History filters its list, chart and totals by any of several labels (or sessions with none), and a label is renamed or deleted from the one label list.
  A totals table under the chart sums the day, week and month around today or the tapped day, and all time: total time, time on target and best streak.
  A chevron folds the chart and the totals away so the list gets the screen.
  Each session row shows its date and start time, the duration, the longest streak, a small curve of its score over the threshold with its average (a program's share of the time on target), and the first line of its notes.
  A row dragged to the left uncovers a bin, which asks before it deletes; Select mode shares or deletes several sessions at once; every file's name says whose it is and when.
- **Session sets** — Select mode's Make a set puts several sessions on one History row, which filters, shares, labels and deletes as its sessions;
  its detail shows their totals, one graph of them end to end with a dashed line at each join, a what-if slider per session and the sessions themselves, each opened or taken out of the set from there.
- **Theme system** — 4 themes (Dark blue, Dark green, Light cream, Light green) with live refresh; custom styled widgets with rounded corners.
- **App icon** — custom EEG brainwave icon and Android presplash.
- **Database location** — Android app-private storage; Linux `~/.local/share/EEGMeditation/` (or `$XDG_DATA_HOME/EEGMeditation/`), Windows `%APPDATA%\EEGMeditation\`, macOS `~/Library/Application Support/EEGMeditation/`;
  a database at an older location (`/sdcard/EEGMeditation` on Android, the project root or next to the binary on desktop) is copied in once.
- **Manual Backup / Restore** — Settings → Data backup writes a transaction-safe copy of the database (SQLite online backup API) to a file you choose in Android's save dialog or a desktop file dialog;
  Restore validates the file, refuses the database in use, replaces the database and closes the app for a relaunch.
- **Adaptive landscape layout** — fixed graph height when the viewport is tall, scroll mode when it is short (the graph would fall below dp(400)); the controls sit inside the scrollable body.
- **Multi-hour locked-screen sessions on Android** — a foreground service and a partial wake lock keep the session running with the screen off;
  EEG compute and audio volume updates run on a daemon thread independent of Kivy's main loop, and audio plays through the lock as Android `MediaPlayer`s (`USAGE_MEDIA`) instead of the SDL2 mixer.
  On phones whose maker closes background apps anyway (Huawei, Xiaomi, Samsung, …), the app explains at your first Start what to allow (battery optimisation; Huawei's App launch) and keeps the buttons in Settings → Device.
- **Global crash handler** — an in-app dialog with a readable crash report and a button that copies it, formatted for a GitHub issue.
- **Bottom stats toggle** — the stats card switches between live metrics and session aggregates; a tap on its Target sets the threshold.

## Documentation

- [User Manual (English)](docs/USER_MANUAL.md), [User Manual (Ukrainian)](docs/USER_MANUAL_UA.md)
- [Architecture](docs/architecture/README.md): how each subsystem works and why
- [Android release signing](docs/ANDROID_SIGNING.md)
- [Formula comparison tools](tools/COMPARISON.md), [EEG stream splitter](tools/SPLITTER.md), [demo video and screenshots](tools/VIDEO.md)
- [Changelog](CHANGELOG.md), [Contributing](CONTRIBUTING.md)

## Project Structure

```
main.py              # Entry point; --serial PATH reads a serial device instead of Bluetooth
app/
├── config.py        # Tunable parameters (SIGMOID, METRICS, APP), DB paths
├── eeg/             # Headset streams (Bluetooth, serial, mock), ThinkGear parser, bands
├── metrics/         # MetricsEngine, custom formulas, noise detection
├── session/         # Session state machine, 2 Hz tick, checkpoints, scoring, programs
├── audio_feedback/  # AudioEngine: feedback, alerts, timer gong
├── storage/         # SQLite, backup and restore, file and Android storage helpers
├── settings/        # Per-profile settings registry
├── ui/              # The app (app_manager.py), screens, theme, widgets
└── assets/          # Icon font, in-app help, app icon and presplash
android_src/         # The session's Android foreground service, the fit between the system bars (Java)
android_hooks/       # Build-time fixes to the manifest and theme python-for-android renders
docs/                # User manuals, architecture, Android release signing
tests/               # pytest suite
site/                # The landing page (GitHub Pages), English and Ukrainian
tools/               # Bluetooth diagnostics, stream splitter, replay, side-by-side comparison; video/: the demo video
```

Module by module: the [module map](docs/architecture/modules.md) and [docs/architecture](docs/architecture/README.md).

## Shamatha Formula

Vernihor formula (Windows variant, confirmed by data fitting):

```
score = max(0, avg(ratio, 4) * 0.75 - 0.3) * 100
```

Where:
- `ratio = (s_alpha1 + 0.8 * s_alpha2) / (s_beta2 + s_beta1 + 0.4 * s_theta + 0.08 * s_delta)`
- `s_X = sqrt(X / (delta + theta + alpha1 + alpha2 + beta1 + beta2))` — sqrt-normalized relative bands
- `avg(ratio, 4)` — rolling average over 4 unique NeuroSky samples (1Hz)
- Duplicate samples from 2Hz polling are skipped

Distraction, Sinking and Subtle distraction are in [metrics-scoring.md](docs/architecture/metrics-scoring.md).

## Setup (Desktop Development)

```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies: requirements.txt runs the app, requirements_dev.txt adds the tests and build tools
pip install -r requirements_dev.txt

# Run tests (skips the ones marked slow)
python -m pytest tests/ -v

# Run all tests including the slow ones: before every push
python -m pytest tests/ --run-slow

# Run application
python main.py

# Run with serial device (e.g. from splitter)
python main.py --serial /tmp/mindwave_b
```

## Building

### Linux

```bash
./build_linux.sh
# Output: dist/EEG_Meditation_Trainer/EEG_Meditation_Trainer
# Package: tar czf EEG_Meditation_Trainer_linux.tar.gz -C dist EEG_Meditation_Trainer
```

Requires Python 3.10-3.12, `build-essential`, `pkg-config`.
The script creates `build_venv`, installs the pinned Kivy, Pillow and PyInstaller, and builds with PyInstaller.

### Android

```bash
./build_android.sh            # debug build: bin/eegmeditation-*-debug.apk
./build_android.sh release    # release build: bin/eegmeditation-*-release.apk (GitHub, sideloading)
./build_android.sh play       # Google Play bundle: bin/eegmeditation-*-release.aab

# Install, or deploy and run with the log (buildozer is in build_venv_android, which the script creates)
adb install bin/eegmeditation-*-debug.apk
buildozer android deploy run logcat
```

Requires Python 3.10-3.12 and JDK 17 (check with `java -version`).
The first build downloads the Android SDK/NDK (~1.5 GB) and takes 15-30 min.
The SDK is Buildozer's own (`~/.buildozer/android/platform/android-sdk`): the script installs into it the build-tools and Android platform the spec needs.
After a build error, run `buildozer android clean` and build again.
Release signing in CI: [docs/ANDROID_SIGNING.md](docs/ANDROID_SIGNING.md).

System deps (Ubuntu/Debian):
```bash
sudo apt-get install -y build-essential git zip unzip autoconf libtool \
    pkg-config zlib1g-dev libncurses5-dev libncursesw5-dev cmake \
    libffi-dev libssl-dev automake openjdk-17-jdk
```

### Windows

```bat
build_windows.bat
REM Output: dist\EEG_Meditation_Trainer\EEG_Meditation_Trainer.exe
```

Requires Windows 10/11 and Python 3.10-3.12 from [python.org](https://www.python.org/downloads/), on `PATH` (`python --version` must work).
The script deletes `build\` and `dist\`, creates `build_venv`, installs `requirements_windows.txt`, and runs `python -m PyInstaller eeg_meditation.spec --noconfirm`.
To distribute, zip the whole `dist\EEG_Meditation_Trainer\` folder: the exe runs from it without a Python install.

- **Missing DLLs**: check that `kivy_deps.sdl2` and `kivy_deps.glew` are installed; the spec bundles their binaries.
- **Black screen at start**: set `console=True` in `eeg_meditation.spec` to see the errors.

### macOS

macOS builds run in CI (the `build-macos` job in `.github/workflows/release.yml`); a local build follows that job:

```bash
brew install sdl2 sdl2_image sdl2_mixer sdl2_ttf pkg-config
pip install kivy==2.3.0 pillow==10.4.0 pyinstaller==6.11.1
pyinstaller --name "EEG_Meditation_Trainer" --noconfirm --clean --onedir --windowed \
    --icon app/assets/icons/icon.icns main.py
# Output: dist/EEG_Meditation_Trainer/
```

Add the job's `--hidden-import` flags, then copy Kivy's `data` and `modules` into the bundle as its next step does.
Requires Python 3.10-3.12, macOS 13+.

### CI

```bash
# CI: build single platform
gh workflow run release.yml -f platform=linux  # or windows, macos, android, all
```

Pushing a `v*` tag builds all four platforms and publishes a GitHub release with their packages.

## Configuration

All tunable parameters in `app/config.py`:

- **SigmoidConfig** — k and midpoint of the subtle-distraction sigmoid
- **MetricsConfig** — Cmax, rolling window size, threshold default, limits
- **AppConfig** — update frequency (2 Hz), graph window and session limit (3 h), flush interval, audio and alert settings, DB path

## Disclaimer

This software is provided for educational and personal exploration purposes only.
It is **not a medical device** and must not be used for medical diagnosis, treatment, or any clinical purpose.
EEG data from consumer-grade headsets (NeuroSky MindWave) is inherently noisy and should not be relied upon for health decisions.
Use at your own risk.

## Tech Stack

- **Python 3.10-3.12** — Core language
- **Kivy 2.3.0** (2.3.1 on Android) — Cross-platform UI; audio through SoundLoader on desktop and Android's `MediaPlayer` on Android
- **SQLite** — Session, metrics, user profile storage
- **Buildozer** — Android packaging
- **PyInstaller** — Desktop executable packaging (Linux, Windows, macOS)
