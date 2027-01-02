# App lifecycle, platform and build

The user gate and profiles, the Android back button, error reporting, the Linux clipboard, test guardrails, and build/CI specifics.
Hard rules are summarized under **Invariants** in [CLAUDE.md](../../CLAUDE.md); this file holds how the subsystem works and why.

## Flows and the app context

- The app builds the screens (`_build_screens`) and the classes that own each concern (`_build_flows`: `RunningSession`, `HistoryFlow`, `SessionDetailFlow`, `ProfileGate`, `Profiles`, …), wires the screens' hooks to them,
  and gives each the same `AppContext` (`app/ui/app_context.py`, built once by `_make_context`).
  It holds what a flow reaches the app through: the database, the active profile (`user_id`, `activate_user`, `require_user`), the main thread (`on_main`), navigation (`switch_screen`);
  the user's dialogs (`info`, `toast`, `confirm`), the profile's settings (`setting`, `change_setting`: a held value and its one change path, `setting_changed`: a widget-held one's write, `after_settle`: a continuous input's change once it settles, `save_settings`);
  and `SessionAccess` (whether a session runs or waits for the headset, its row, the refusal while it runs, its discard, an edited formula line for it).
  A flow takes the context and then only what is its own (its screens, the objects it works with); the context's callables read the app when called, so they see the profile and the session as they are then.
  A test of one flow builds the flow by its constructor on `tests/_context.stub_context()` (no profile, no session, UI calls at once or mocks);
  it takes any field, a `SessionAccess` field included, and a test helper takes them through `context_fields(deps)`.
  A test of the app uses the app's own context, on the built app.

## User gate and profiles

- **Hard user gate:** the app is never usable with no active user.
  `build()` gates on `resolve_startup_user(db)` (`app/ui/startup.py`: the resolved uid, or `None`; through `_restore_last_user`), not on whether users exist:
  after a reinstall, a restored DB, a deleted active profile or a corrupt `last_user_id`, users exist but none is current.
  The gate is `ProfileGate` (`app/ui/profiles.py`, the app's `_gate`); `ProfileGate.open(delay)` is its one entry (build, `on_resume`, a profile delete, a failed gate pick):
  it disables the bottom nav synchronously (no cold-start tap window) and opens the blocking picker (`_show`, its `_gate_popup` kept open by `Navigation.on_keyboard`).
  `on_resume` re-enters the gate if the process resumed unset; deleting the active profile, or the last one, re-enters it too.
  Per-user handlers use `_require_user(action)` (surfaces a message, returns the uid or `None`) instead of a bare silent `return`:
  `ProgramSettings.on_save`/`on_load`/`on_delete`, `FormulaSettings.on_load`/`on_delete`, the series picker's saved-formula Choose;
  in `ProgramSettings` an empty name and a full library (`_save`) surface a message too.
  History/Diary go through `history_flow.sessions_for_view(db, uid)`: the active profile's sessions, and `[]` for an **unset** user, so `_current_user_id=None` never leaks every profile's sessions (`get_all_sessions(None)` lists them all).
  **Every path that picks a profile goes through `_activate_user(uid)`** (sets the id, stores `last_user_id`, loads the settings):
  startup restore, the gate's create (`ProfileGate.complete_first_run`) or pick (`ProfileGate.pick_existing`), and Settings' switch (`Profiles.on_switch`).
  An activation that skipped the load would leave the previous profile's (or the default) values in memory under the new one, for the next flush (e.g. the pre-backup save) to write over its stored settings.
  The headset is loaded the same way: the profile's own or none, never the last profile's (`Headset.load`, [eeg-bluetooth](eeg-bluetooth.md#connection)).
  `Profiles.on_switch` to another profile is refused through `SessionControls.refused` while `RunningSession.live()` ("Session in progress", the picker snapped back via `Profiles.refresh`):
  the running session owns its loaded timer/threshold/sound settings and saves under the profile it started with.
  Any other pick there, the active profile's own too, answers with a toast that names the profile (#121).
  Every screen marks the active profile at its top right with a `ProfileBadge` (`app/ui/widgets/profile_badge.py`): its initial in a circle of its own colour;
  a tap opens Settings → User profile (`_show_profiles`), during a session too, where the switch is what is refused;
  `_activate_user` draws the badges and `_deactivate_user` clears them (`_show_profile`), so no path that changes the profile can leave a screen naming another.
- `DatabaseManager.create_user` raises `UserExistsError(user_id, name)` on a duplicate.
  The first-run popup and Settings → User profile use the shared `UserPickerForm` widget (`app/ui/widgets/user_picker.py`);
  its "Use existing" button goes through `ProfileGate.pick_existing(user_id)` at the gate, and in Settings switches profile through `Profiles.on_switch`.
  The gate's create and pick both close it through `ProfileGate._leave`, which opens it again when no profile ended up active (a name it doesn't take, a profile whose row went).
  A profile's delete (`Profiles.on_delete`) leaves its session to the app (`_on_profile_deleted`) and, with no active profile left, clears it (`_deactivate_user`) and opens the gate.
  The picked profile is activated by id as it is (`_activate_user`: its own headset); typing an existing name at the gate picks it the same way, so first run never overwrites a profile's settings.
  Each row reads its profile's session count as it is drawn (`session_counter`: `Profiles.count_sessions` → `count_sessions`, one `COUNT(*)` leaving out `RunningSession.running_id()`, so the sessions History lists);
  a failed read logs and shows the row without its count.
  Settings draws the rows again each time it is entered, and at a session's end when it is the screen shown (a timer can end a session there).

## Android back button

- Android hardware back button (`Navigation.on_keyboard`, `app/ui/navigation.py`, bound to `Window.on_keyboard`): it consumes key 27 (returns `True`) so Kivy's default exit-on-escape never fires, then routes by precedence.
  `Navigation` is also which screen shows: a bottom tab (`on_tab`), a flow's `ctx.switch_screen` (`switch`: the screen refreshed as it is entered, by its `ScreenHooks.entering`: History's stale list, the Session screen's duration picker; and its tab marked).
  When the app comes back (`on_resume`, then `_refresh_ui_after_resume`), `Navigation.resumed` runs the shown screen's `ScreenHooks.resumed` (History: `on_pre_enter`, which redraws the chart and totals on another day), then `ShownSession.resumed` redraws a running session.
  While the user gate is active (`ProfileGate.active`, incl. the pre-popup schedule window), a back press goes to the double-press exit: never into the app, but a fresh-install user who declines to create a profile can still leave.
  Else an open `Popup`/`ModalView` holds the key: one that closes on it (`auto_dismiss`) took it first, a report's dialog does through its own handler (`CrashDialog._on_key`: a stray tap beside it must not lose the report; not under another popup, the profile picker above it at startup),
  and a crash's report and the relaunch popup after a Restore stay; a key nobody takes makes Kivy put the app in the background, or on a desktop quit it;
  else an open fullscreen graph overlay closes (`GraphFullscreen.close()`, which runs its stored `_restore` closure);
  else a screen with a back of its own takes it (`ScreenHooks.back`: the session detail goes back, `SessionDetailFlow.on_diary_back`);
  else any screen but the Session screen switches to it (`Navigation.switch("live_session")`, which marks its tab);
  else, on the Session screen, **a second press within 2 s exits** (`Navigation._exit_on_second_back`), the first showing the in-app toast.
  While the app is leaving (`_leaving`), `_toast` shows the native `android_toast` (`app/ui/toast.py`: `run_on_ui_thread` + pyjnius `Toast`) instead.
  Esc on desktop follows the same chain.
- **The back key reaches the app only through the manifest's `android:enableOnBackInvokedCallback="false"`** (`android_hooks/p4a_hook.py`, `tests/test_p4a_hook.py`):
  from target API 36 Android 16+ handles back itself (predictive back), calls no `onBackPressed` and sends no back key, so SDL never hands Kivy key 27 and one press closed the app.
  Android documents the opt-out as temporary: a later target needs an `OnBackInvokedCallback` that hands the press to SDL as the key.

## On-screen keyboard (Android)

- The window's `softinput_mode` is `"below_target"` (set in `build()`, #167): Android slides the window up, so the text field being typed in stays above the keyboard.
  Kivy's SDL2 window passes the mode to its `show_keyboard`, which gives SDL the focused field's rectangle (`SDL_SetTextInputRect`) only for `below_target` and `pan`;
  `pan` always slides by the whole keyboard's height, pushing a field near the top off the screen, and Kivy documents `resize` as not working with SDL2 on Android.
  SDL's Java side places its hidden input view there, and Android pans the window to keep that view in sight.
  With `''` the window stays put and the keyboard draws over any field in its lower part, such as the label list's New label field.
  Kivy's own shift for the mode reads `Window.keyboard_height`, which is 0 under SDL2 on Android and on the desktops, so it moves nothing: the pan is Android's.
- The place is right only in an unrotated window: `show_keyboard` takes the field's place from the rotated window but subtracts it from the unrotated screen's height.
  So Rotate screen is a desktop's control: a phone turns its screen itself, and its app registers no `rotation` setting, so one stored in a restored desktop database turns nothing.
- The place is sent each time a field takes the keyboard: a focus change releases the keyboard first, so the next field's place goes out (read in Kivy's code, not checked on a phone).
  While a field keeps the keyboard it is sent again only at a tap on the field (SDL, on a return to the app, repeats the one Kivy gave), so one that moves while the user types, such as one in a list that filters as they type, can slide under the keyboard.
- **A tap on the field being typed in asks Android for the keyboard** (`ThemedTextInput.on_touch_down`, `android_jni.show_keyboard`), as Android's own fields do at every tap; one already open stays.
  Kivy asks only when a field gets the focus, and it isn't told when Android closes the keyboard (Back, another app in front; seen on Android 17): the field keeps its focus, and without this a tap on it did nothing.
- Only the field itself is kept in sight: the keyboard covers what is below it, such as a dialog's buttons.
  In a one-line field Enter closes the keyboard and the buttons are back; in the end card's notes it adds a line.
  So on a phone two dialogs stand in the middle of the space above a keyboard of 40% of the window (39% measured on a 1080x2344 phone), their top never above the window's: Share's (#201) and the end card (#207).
  `above_keyboard` asks for it, on a `ThemedPopup` and on a `ModalScrim`.
  They stand there from the moment they open: a field that moved once Android has its place would slide under the keyboard.
- Such a dialog clears the keyboard while it is no taller than the other 60%: not on a phone held sideways, nor the end card on a small phone at a larger text size.
  Its buttons are clear at every size in a window 704 dp tall (a 1080x2344 phone's), but in one of about 590 dp (a 360 x 640 dp phone's, between its system bars) at Normal only: about half covered at Large, hidden at Larger.
  A card that scrolls within the space would show them, but with OK out of sight until it is scrolled, also for a user who types nothing.
  A tap beside the field closes the keyboard, as Android's Back does.
- Tried for #207 and dropped: sending Android a rectangle from the field down to the buttons (SDL's `showTextInput`), so that it slides further.
  A field focused by code gives its place before the layout is done, SDL puts its own rectangle back when the app returns to the screen, and a keyboard taller than assumed would leave the field itself covered.
- `tests/test_soft_keyboard.py` checks the mode on the built app and where the two stand; the pan itself shows only on a phone.

## Android access

- **The app reaches Android only through `app/android_jni.py`**: `on_android()` is the one Android check and `activity()` the one lookup of the app's Activity (`content_resolver()` is its resolver).
  Every caller reads them through the module at call time (`android_jni.on_android()`, never a copied name or a module constant):
  a test fakes the Android check by patching `android_jni.on_android`, and the Activity by patching `android_jni.activity` or the `jnius` it reads.
  `tests/test_android_jni.py` walks the app's code and fails, anywhere else, on the Activity's class name, a `getandroidapilevel` probe, a comparison with `"android"`
  or an import of Kivy's `platform` (which only `kivy_providers` asks, for Linux).
  `config.py` and `crash_handler.py` import it before the app exists, which works because it imports only `app.logger`.
  `tests/test_android_paths.py` runs the Android-only branches with a fake `jnius`: the wake lock, the native toast, the Bluetooth permissions, thread priority and backend, and the crash report's platform.
- **A Python `str` must cross pyjnius as `android_jni.java_string(text)`** whenever the Java method is overloaded:
  pyjnius scores a `str` 10 for both `String` and `char[]` and breaks the tie by sorting signatures (`[C` > `L`), so `Intent.putExtra(EXTRA_TITLE, str)` stores a `char[]` and the SAF save dialog's name comes up blank;
  a `CharSequence` parameter never matches a `str` at all, so `Toast.makeText` raises.
- **The app is laid out between the system bars** (`android_src/.../SystemBars.java`, called once from `build()` through `android_jni.fit_system_bars()`):
  from target API 35 Android 15+ draws an app under the status and navigation bars and the display cutout, and SDL's view knows nothing of insets.
  It pads the Activity's content view by the bars' and the cutout's insets on all four sides, from a Java listener (no Python callback on the UI thread),
  so the SDL surface, and with it the Kivy window, is the area between the bars in either orientation and no layout reads insets; below Android 15 it does nothing.
  The keyboard is not one of those insets, so the window still pans for it ([On-screen keyboard](#on-screen-keyboard-android)).

## Errors and diagnostics

- Global crash handler (`app/crash_handler.py`) installs `sys.excepthook`, `threading.excepthook`, and a Kivy `ExceptionManager` handler;
  all three funnel into a modal dialog that shows a report (`Report`: the app's facts, then the traceback or the detail) as plain text;
  its Copy puts the report on the clipboard as markdown, for a GitHub issue, and nothing is copied without that tap.
  On Linux the copy lasts only while the app runs ([Linux clipboard](#linux-clipboard)), so the fatal banner says to copy and paste it first.
  Its "Close the app" exits via `app.stop()`.
  `report_soft_error(label, detail, *, app=None, force=False)` reports handled-but-significant errors in the same dialog with a non-fatal banner and a "Close" button (no `app.stop`), gated by a 60 s per-label cooldown against spam.
  It reports BT connect failures and other handled failures (e.g. failed saves, backup/restore), and Settings → Device's **Show diagnostics** passes `force=True` to bypass the cooldown.
- Perf instrumentation: `app/logger.py` `timed(label)` context manager logs `[PERF] label: N.Nms` when `EEG_PERF=1` (off by default).
  Wrap a block to benchmark it.
  On the device it needs a temporary `os.environ["EEG_PERF"] = "1"` at the top of `main.py`, since p4a passes no host environment to the app (`p4a_env_vars.txt` holds only p4a's own vars); then grep logcat for `[PERF]`.
  Timing that must always be on stays aggregated instead (see `render_stats` in [eeg-bluetooth.md](eeg-bluetooth.md)).

## Linux clipboard

- `theme` calls `kivy_providers.clipboard_without_commands()` on import, before any text input asks Kivy for a clipboard:
  on Linux it limits Kivy's providers to SDL2 (`kivy_options["clipboard"] = ("sdl2", "dummy")`, `kivy_options["cutbuffer"] = ()`), and logs an error if Kivy had already picked one.
  `dummy` is Kivy's in-app clipboard, the last resort if SDL2's can't load: copy and paste would then work only inside the app, and the crash dialog's copy would not reach other apps.
  Kivy otherwise picks xclip or xsel by running them when the first text input is built, waiting with no timeout:
  bare `xsel` reads its stdin when that isn't a terminal and asks the X selection's owner, so an open stdin or an owner that never answers hung the app (#118), and a stdin that isn't a terminal cleared the user's selection.
  `KIVY_CLIPBOARD=sdl2` alone isn't enough: the cut buffer is picked from xclip and xsel whatever it says.
  SDL2 reads the clipboard itself, with a 1 s timeout (SDL 2.28.5, bundled with the Kivy 2.3.0 wheel); Kivy builds a text input's clipboard at construction only on Linux, so Android and the other desktops are untouched.
  The cost: no cut buffer, so no middle-click paste or select-to-copy in text inputs, and Kivy logs one CRITICAL "Unable to find any valuable Cutbuffer provider" line per start;
  SDL2 holds a copy only while the app runs, so without a clipboard manager it is gone at exit.
  `tests/test_linux_clipboard.py` builds the first text input through the app's import chain with stand-in commands that never answer,
  and unit-tests `clipboard_without_commands()` on Linux, after Kivy has already picked a clipboard, and on the other platforms.

## Tests

- Every object under test is built by its real constructor: a flow on `stub_context()`, the app by its constructor and `build()` on a temp DB, as `main.py` does (`tests/_app.py`).
  Two conftest fixtures hand the app out.
  `fresh_app` is one app for the whole run (`SharedApp`): each test takes it on a new default profile, after the app's own paths have ended what the last test left
  (a session discarded, a start cancelled, popups closed, the last profile deleted), and the same cleanup runs after the test.
  `build_app(seed)` builds a private app on a DB the test seeds, for a test that needs the gate, its own stored profiles, or that restores or closes the app.
  Both stub only the paired-device listing and the crash handler's install (its hooks are process-wide), and put back the theme, text size, line colours and the Window's rotation and key bindings.
- One shared app, because a built app that is dropped is never fully freed:
  Kivy 2.3.0's Python 3.12 wheel keeps a traceback for each `ReferenceError` its widgets' teardown catches, about 30,000 objects (3.5 MB) per app, and every later collection walks them.
  A build per test took the suite from under 3 minutes to over 6; so the tests that use either fixture also run after all the others (`pytest_collection_modifyitems`),
  where the app's process-wide state and what the private builds leave behind reach no other test.
- A session in those tests is the app's own, with the test in place of its runner and the headset (`tests/_app.py`):
  `start_ticked_by_hand` starts a demo session without its runner (its commands run where they are sent) and runs the ticks it is asked for;
  `FedSession` feeds each tick the headset's sample and the engine's result; `start_connecting` leaves a Start in its BT wait on a reader that starts without Bluetooth;
  `HeadsetSession` is a headset's session whose link (connected, seconds since the last packet) the test sets.
  `tests/test_real_constructors.py` fails on any `__new__(` call in a test.
  A tick run with the main thread held shows what a locked phone does; `frames()` is the unlock.
  `tests/test_app_build.py` and `tests/test_session_runner.py` run demo sessions on their real runner, at ten times its rate (the `fast_ticks` fixture).
- A test moves Kivy's time past a timer (a settle window, a delayed reveal, a scroll view's timeout) or a glide instead of waiting for it:
  `KIVY_CLOCK` (`tests/_app.py`) is the time the Clock reads, and so are the touches' times, a double or triple tap's, a flick's speed and a pressed button's minimum show, which Kivy reads from Python's clock.
  `KIVY_CLOCK.advance(seconds)` runs what is due by then in one frame;
  `KIVY_CLOCK.run(seconds, until=...)` runs frames 1/60 s apart (Kivy's default frame, the one its fling physics are tuned to), so a glide, a fling or a gesture's touches move as in the app, with no real wait.
  A fixed real-time wait costs its length on every run and races the frames: one slow frame on a loaded full suite lands the timer after the wait has ended.
  `KIVY_CLOCK.held()` stops real time from counting, for a test that checks a timer is not yet due.
  `KIVY_CLOCK.busy(seconds)` moves the time on with no frame, as a slow handler's work does: a timer counts from the start of the frame that set it.
  `KIVY_CLOCK` replaces Kivy's time (the Clock's and those readers') from the import of `tests/_app.py` to the run's end, and an advance outside `held()` keeps the Clock that far ahead of real time: a timer armed before it and still pending comes due that much sooner.
  It needs `KCFG_GRAPHICS_MAXFPS=0`: with a frame cap, a held Clock never reaches the next frame's time.
  The scroll tests (`test_settings_scroll.py`, `test_scroll_jump.py`) run held from their fixture on: a gesture is the same frames on every run.
- A test that reads a layout waits for it with `settle()` (`tests/_app.py`): frames until no one-shot Clock event (a layout, a texture, a redraw) is due, failing after 30.
  A fixed count of frames pays for every frame on every change, and a text-size view's change settles in one to three.
  A timed event (a scroll bar's fade, a toast's dismissal) is not waited for: a test that needs it moves the Clock past it.
- The checks that walk every screen share its views (`tests/_views.py`): each screen or dialog on a 360 dp wide holder, and the states it is checked in, one after another on one build.
  `test_text_size.py` walks them at each text size and `test_design_rules.py` for the [design rules](ui-design.md#the-rules-tests); a state added there is checked by both.
  Building the screens is most of a walk's time, so a file's checks share one: `check_views(*checks)` runs them all on each state, and the file's cached `_walked` hands each test what its check found.
  A new check joins that walk. It leaves the screen as it found it, and answers with values, not widgets: the walk's screens are gone when a test reads it.
  A state names in `SHOWS` the texts it brings on screen, and the walk fails where it doesn't: an action that reaches nothing would pass every check unseen.
  What they know to break a rule today is listed in `tests/_design_inventory.py`, #182's inventory: a fix removes its entry, a new violation is fixed, not added.
- `conftest.py` keeps a run's time out of what no test looks at:
  - Garbage collection: a full collection walks every live object, and what Kivy leaks (below) makes each one slower than the last.
    Before each file `_young_heap` collects and leaves what survived out of later walks (`gc.freeze()`), and a higher threshold (`gc.set_threshold`) makes collections rarer.
    A running animation is held by Kivy with the screen it runs on, so a test's fades and glides run out as it ends (`KIVY_CLOCK.finish_animations()`).
    They are never cancelled: a popup whose closing fade is cancelled stays on the window.
  - Drawing: a frame lays the widgets out and draws nothing (`_frames_not_drawn`).
    A test that reads the window's pixels is marked `drawn` (without it `Window.screenshot` fails the test).
    So is one walk of every screen, `test_every_view_draws_in_every_state`: a canvas that can't be drawn fails it.
  - The disk: the tests' SQLite connections don't wait for it (`PRAGMA synchronous=OFF`).
- A test that checks a widget follows a theme switch or a text size change puts it on the window first, `on_window(*widgets)` (`tests/_app.py`) or a holder there:
  a change reaches a widget off the window only as it is next attached ([ui-theme](ui-theme.md)), and the app's root is off it in tests, built by `build()` with no `App.run` (`on_window(app._float_root)` puts it there).
  It takes them off at the block's end and puts them back at the size and place they had: the window lays them out at its own size, and a later test on the shared app reads its layout.
- `tests/test_silent_failure_guardrail.py` is an AST guardrail run on every `pytest` (issue #29 invariant): it scans `app/` and fails on
  a **silent user-gate return** (`if not self._current_user_id: return/pass`, or through a local alias of it, with no user-feedback call)
  or a **discarded bool-returning DB write** (the result of a public `DatabaseManager` method annotated to return a bool, e.g. `update_session_notes`, ignored).
  A legitimately-silent site is grandfathered with a standalone `# silent-ok: <reason>` marker (not a ruff noqa code) that must carry a reason.
- `conftest.py` sets `KCFG_GRAPHICS_MAXFPS=0` before Kivy loads: tests pump frames themselves, and the 60 fps cap only slept between them.
  It adds `--run-slow` (tests marked `slow` are skipped without it; the pre-push run passes it) and `_restore_config`, so a test's change to `APP`/`METRICS`/`SIGMOID` doesn't reach the next file.
  `_temp_files_in_basetemp` points `tempfile` at pytest's basetemp, which pytest rotates, for the temp files tests leave.
  `_sounds_kept_in_basetemp` points `APP.BUILT_IN_SOUNDS_DIR` at one folder there for the whole run: the first `AudioEngine` generates the built-in sounds, the others reuse them, and none is written to the app's own folder;
  a test of the keeping itself takes a folder of its own (`tests/test_kept_sounds.py`).
  It also removes Kivy's Python-2-only `ObservableList`/`ObservableReferenceList.__setslice__`.
  Kivy 2.3.0's Python 3.12 wheel is built with Cython ≤ 3.0.0, which leaks the traceback of every exception caught inside compiled code (fixed in Cython 3.0.3, cython#5724).
  Those methods always raise AttributeError and Kivy calls them on every `pos`/`size` read and change, so over a run the leaked tracebacks grew to millions of objects that every full collection rescanned;
  without them Kivy takes its `__setitem__` fallback directly.
  The rest of the leak, `WeakProxy.__ref__` raising on dead proxies while Kivy unbinds a dropped widget, stays: removing it would mean copying Kivy's code.
  The app keeps Kivy as it is: it builds its screens once, so its leak stays small.
- `tests/test_docs_format.py` keeps tracked Markdown one sentence per line, so an edit diffs as the sentences it changed:
  it fails on a prose line over 400 characters (tables and fenced code are exempt, and a code fence must close) and on `CLAUDE.md` over `CLAUDE_MD_MAX` (12,000), since every Claude Code session loads it.
  It lists the files with `git ls-files`, so untracked local notes (`IMPROVEMENTS.md`) aren't judged, and it skips outside a git checkout.
  A failure is fixed by breaking the line at a sentence or clause boundary: a single newline inside a paragraph renders as a space.

## Build and CI

**Removing an Android requirement doesn't remove it from local builds.**
p4a keeps it installed in `.buildozer/android/platform/build-arm64-v8a/build/python-installs/eegmeditation/arm64-v8a/`
and keeps reusing the dist `.buildozer/android/platform/build-arm64-v8a/dists/eegmeditation/` (its `dist_info.json` lists the recipes it was built with; a superset of the current ones still counts as a match),
so every later APK keeps bundling it.
After dropping a requirement, delete that package from `python-installs/` and the `dists/eegmeditation` folder (the next build recreates the dist in about a minute), then check the bundle:
site-packages live inside `lib/arm64-v8a/libpybundle.so`, a tar inside the APK.
CI builds start clean and are unaffected.

- The Windows dependencies are one list, `requirements_windows.txt`, which `build_windows.bat` and the CI job both install:
  it pins `kivy[base]` and lets Kivy choose its `kivy_deps` (Kivy 2.3.0 requires `kivy-deps.sdl2 ~=0.7.0`, so an explicit 0.8 pin can't resolve), and adds `pywin32` for the spec's `win32timezone`.
- Windows CI build sets `KIVY_DOC=1` in the PyInstaller spec (`eeg_meditation.spec`) to prevent GL init on the headless runner;
  Kivy data paths (`kivy_install/data/`, `kivy_install/modules/`) are constructed manually instead of importing `kivy.tools.packaging.pyinstaller_hooks`.
- Linux CI uses system Python (ubuntu-24.04) instead of `actions/setup-python` to get `socket.AF_BLUETOOTH` support.
- The MDI icon font's path (`_ICON_FONT_CANDIDATES` in `app/ui/theme.py`) tries several candidates for cross-platform compat (standard, Android, fallback).

- **Java sources** live in `android_src/` (a Gradle source root, `android.add_src`); a service there is declared with `--native-service=<class>` in `p4a.extra_args`, which p4a's manifest template writes without `android:process`.
- **The Android toolchain meets Google Play's target-API rule** (`buildozer.spec`, #23): target API 36, minimum API 24, NDK 28c (16 KB page alignment, which Android 15+ devices with 16 KB pages need),
  p4a at a pinned `develop` commit (its latest release fails default builds, p4a#3364), Python 3.11.5 and Kivy 2.3.1 on the phone:
  newer p4a compiled Kivy 2.3.0 with Cython 3.1, which fails on its `shader.c` and `texture.c`; its recipe builds 2.3.1 with `cython<=3.0.12`.
  The desktops keep Kivy 2.3.0 (`requirements.txt`): 2.3.1 freezes at the first sound on Linux (kivy#9023), a path Android's MediaPlayer sound never takes.
- **`build_android.sh` is the one Android build path, locally and in CI**: it makes `build_venv_android` with Buildozer 1.6.0 and installs the SDK packages the spec leaves to it.
  The spec sets `android.skip_update`: Buildozer 1.6.0 rewrites a release-candidate build-tools name (`38.0.0-rc1` as `38.0.0rc1`), asks sdkmanager for a package that doesn't exist, then fails its `aidl` check.
  So the script installs `platform-tools`, `build-tools;37.0.0` and the spec's `platforms;android-<api>` through Buildozer's own sdkmanager, after `buildozer android update` downloads the SDK on a clean machine.
- `./build_android.sh play` builds the Google Play bundle, `bin/*-release.aab`, by overriding the spec's release artifact through the environment (`APP_ANDROID_RELEASE_ARTIFACT=aab`); `release` stays the APK for GitHub and sideloading.
  The release workflow builds both when the signing secrets are set and uploads the bundle as the `android-play-bundle` artifact, which the GitHub release doesn't carry ([ANDROID_SIGNING](../ANDROID_SIGNING.md)).
  The release carries the APK twice: under its built name, which has the version, and as `EEG_Meditation_Trainer_android_arm64.apk`, the fixed name the landing page's `releases/latest/download/` link needs, as the desktop archives have.
- **The version code is pinned** (`android.numeric_version`, `tests/test_android_manifest.py`): Play, and Android over an installed APK, refuse an update whose code is not higher than the one they have.
  p4a derives the code from the minimum API by a formula it has changed before, so a p4a update or a minimum-API change could lower it;
  the pin is that formula with the minimum API fixed at 24: `10`, `24`, then major·10000 + minor·100 + patch (1.5.0 is 102410500), raised with `version`.
- **`android_hooks/p4a_hook.py`** (`p4a.hook`) edits what p4a renders into the dist before Gradle builds it, and fails the build when p4a's template no longer holds the text an edit expects:
  it gives the session service `foregroundServiceType="mediaPlayback"` (target 34+ refuses an untyped `startForeground`, and `--native-service` declares none),
  gives p4a's activity style `KivySupportCutout` the parent `Theme.NoTitleBar`: with none it falls back to the target's light default theme, and Android 15+ then forces dark buttons on a light navigation bar;
  and keeps the back key the app's ([Android back button](#android-back-button)).

## Background running (Android)

- **A maker's power manager can close the app at foreground-service priority.**
  Huawei's PowerGenie (EMUI 9+) force-stops the whole package during a locked session with the process at adj 200, the foreground-service level:
  `am_kill … 200, stop org.eeg.eegmeditation from pid … iAwareF[PowerGenie]` in the events buffer.
  Neither the in-process foreground service ([session](session.md#screen-lock-and-android)) nor a separate-process keep-alive prevents it, and it doesn't happen in every locked session.
  PowerGenie's rules aren't published: it kills apps outside a built-in whitelist, and no API adds one (dontkillmyapp.com).
  The user-side lever is Battery › App launch › Manage manually.
- **`PowerExemption`** (`app/ui/power_exemption.py`, the app's `_power`) does what the app can: it reads Android's battery optimisation (`PowerManager.isIgnoringBatteryOptimizations`) and the maker (`Build.MANUFACTURER`).
  A maker's own setting has no API, so for `AGGRESSIVE_MAKERS` (dontkillmyapp's 3-of-5 or worse) it can only explain and open a screen.
  `offer_once(then)` stands before the session controls' Start: with something to allow it shows the alert, whose buttons open the phone's screens while it stays open and whose Start session goes on to `then`; every other Start goes on at once.
  So it is asked at the first use of what needs it, not at the app's start (rule 16 of [ui-design](ui-design.md)).
  Start session records `power_alert_shown` app-wide, since it is the phone's setting; a Cancel or a tap outside leaves it for the next Start.
  A phone with nothing to allow isn't marked, so a lost exemption still gets the alert, and an alert that fails to build is logged and the session starts.
  `refresh` keeps Settings → Device's row (`DeviceSection.show_power_state`, attached only when Android answers) current at every start and resume, since the user may change it in the phone's settings.
- **Screens it opens**: the first that opens (`android_jni.open_first`), on Android's UI thread; none (or a JNI failure building them) → a toast.
  There is no `resolveActivity` check: from Android 11, at target 30 and above, it can't see other apps' screens without a `<queries>` entry and would skip one that is there.
  Battery: `ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS`, Android's own dialog, which needs the `REQUEST_IGNORE_BATTERY_OPTIMIZATIONS` permission;
  Google Play allows it only for some kinds of app;
  without the permission the dialog closes at once with no error, so the list after it (`ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS`, the fallback where the dialog isn't on the phone) is never reached:
  a Play build (#23) must open the list instead of the dialog.
  Huawei and Honor: App launch, `com.huawei.systemmanager/…startupmgr.ui.StartupNormalAppListActivity`, then the older `…appcontrol.activity.StartupAppControlActivity`;
  EMUI 12 refuses both to other apps (they need `com.huawei.permission.external_app_settings.USE_COMPONENT`, `signature|privileged`),
  so then the Battery screen (`POWER_USAGE_SUMMARY`, Huawei's `HwPowerManagerActivity`), where App launch is one tap away, and the advice names that path.
  App info (`ACTION_APPLICATION_DETAILS_SETTINGS`) comes last, and it is the only screen for the other makers: on EMUI 12 it has no battery or launch setting at all.
  On EMUI 12 `isIgnoringBatteryOptimizations` can answer true while `dumpsys deviceidle` lists no user app, so on Huawei the Battery line can be missing though nothing was allowed.
  Honor phones on MagicOS moved it to `com.hihonor.systemmanager`, with no confirmed screen name: they get the Battery screen, or App info.
