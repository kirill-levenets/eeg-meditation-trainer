# EEG sources and Bluetooth

How EEG data reaches the app: the mock and NeuroSky streams, the Bluetooth link and its reader lifecycle, the BT wait at session start, and the diagnostic tools.
Hard rules are summarized under **Invariants** in [CLAUDE.md](../../CLAUDE.md); this file holds how the subsystem works and why.

## Sources

- **EEG sources** (`app/eeg/`): `mock_stream_v2.py` (mock with frequency-based synthesis, NeuroSky-compatible format) and `neurosky_stream.py` (the real headset's reader and its sample);
  `bt_links.py` (the links to the headset) and `thinkgear.py` (the ThinkGear protocol: its packet codes and `ThinkGearParser`).
  The parser reads a payload as data rows (`_rows`): a single-byte code's key and type come from one table, and a band row of either width (3-byte integers, or 4-byte floats) goes through one decoder (`_bands`); an unknown code, or a band row of another length, is skipped.
  Both produce 8 band powers, a raw waveform at the headset's 512 Hz (`APP.RAW_RATE_HZ`, by which the graph counts its seconds) and eSense attention/meditation.
  The real stream tracks `_last_packet_time` for stale-data detection and parses battery level (code 0x01, though TGAM hardware doesn't send it); `reset_sample_state()` clears its cached values for a new session.
- **The bands** (`app/eeg/band_spec.py`):
  the 8 bands in their `ASIC_EEG_POWER` (0x83) order, each with the app's name (Alpha 1 for NeuroSky's "low-alpha", matching the custom-formula variables) and its ThinkGear protocol range (delta 0.5–2.75 Hz … gamma2 41–49.75 Hz).
  It also holds the 5 grouped bands, each spanning its sub-bands (the hardware's bands leave gaps: 9.25–10, 16.75–18 and 39.75–41 Hz).
  `thinkgear.BAND_NAMES` takes its order from it; the band table and the live and diary band graphs take their names and their 5-band sums (`group_powers`) from it.
  So do the metrics engine (`derive_bands`, `total_power`), the formula replay (`formula_vars_from_row`) and the live band record, so a replayed formula sees exactly the live inputs.
  The band graphs share one scale table and one colour table with the band table's bars (`band_totals.BAND_SCALES` / `BAND_COLORS`).
  The mock's `BAND_FREQ_RANGES` (`mock_stream_v2.py`) are its own invented synthesis bands, not these.

## Connection

- NeuroSky Bluetooth uses pyjnius on Android, a Python `BTPROTO_RFCOMM` socket on Linux, and pyserial over a virtual COM port on Windows.
  Each is a `Link` in `bt_links.py` (`AndroidRfcomm`, `LinuxRfcomm`, `WindowsSerial`, and `SerialDevice` for a `--serial` path), which owns its handles and connects, reads and closes them;
  the platform is told apart in one place (`_platform_link`), which picks the link (`link_for`) and the paired-device scan (`scan_paired`, each platform's next to its link).
  `NeuroSkyStream.start()` makes the one link to the selected headset; the reader connects, reads and reconnects through it.
  Desktop Linux falls back to PyBluez when `socket.AF_BLUETOOTH` is missing (common in PyInstaller bundles).
  The link is kept open between sessions (a session stop doesn't close it) to avoid RFCOMM EBUSY and ThinkGear reinit failures.
  On app exit the socket is not closed explicitly (`on_stop`): the kernel closes it while BlueZ may keep the ACL link, for a faster reconnect at the next launch.
  A session whose headset sends no packets for `STALE_DATA_THRESHOLD` (10 s) is stopped and saved (`SessionWatch.check_stale`, `app/session/session_watch.py`, `RunningSession.watch`;
  each tick it also checks the recording limit, follows the headset's link and warns once of a low battery or power-line noise).
  The selected headset's link as it is is drawn by `Headset.show_selected`, on the Session screen's label (its marker: a green dot connected, a grey ring not) and in Settings › Device's status line:
  at a pick or rename, a profile load, a demo's start and every session's teardown, and at each change of the link.
  While a session runs, its ticks follow the link (`LinkChanged`): a lost link shows as connecting (an amber ring), since the reader reconnects, and plays the disconnect alert.
  Outside a session a 1 s main-thread watch follows it (`Headset._watch_link`), since the link outlives sessions and its reader reconnects or gives up on its own: after a session the label says whether the link is still up.
  In a demo session the label says Demo with a grey ring, connected to nothing, while Settings still shows the selected headset and its link; with no headset selected the label says No headset.
  Only the BT wait's connecting screen draws its own (`Connecting`).
- **The app reads paired devices and never discovers, so it asks for no location permission on any Android version** (`buildozer.spec`, `tests/test_android_manifest.py`):
  `BLUETOOTH_SCAN` is declared `neverForLocation` and used only for the `cancelDiscovery()` before a connect, and `BLUETOOTH`/`BLUETOOTH_ADMIN` stop at API 30, which Android 12 replaced.
  `request_bt_permissions` asks for `BLUETOOTH_CONNECT` and `BLUETOOTH_SCAN` at a paired scan, on Android 12+ only and only for the ones not granted yet (`missing_permissions`).
  It waits for the user's answer (p4a's `android.permissions`, up to `_ANSWER_S`), so the scan goes on with it: a fixed 2 s wait found no headset when the answer took longer.
  A connect never asks: its own time limit is shorter than a slow answer, so a Start without the permission scans first, the profile's headset saved or not (`Headset.ready`), and a refusal ends it on the retry screen.
  The main thread makes the request, the asking thread waits: p4a hears the answer through a Java callback, whose classes a thread started by Python doesn't find (`ClassNotFoundException`, and no question on screen).
- **Android's question comes only after the user knows why**: its own text names "nearby devices" and no reason.
  A new profile gets a card first (`Headset.explain_bluetooth`, `WHY_BLUETOOTH`: Continue scans, Not now puts it off until Start), a profile load doesn't scan while a permission is missing, and Start and Settings' Scan and Show diagnostics ask when tapped.
- **The selected headset is the active profile's own, or none.**
  Every profile load (`_load_user_settings` → `Headset.load`, so startup, a switch and a first-run pick) selects the profile's saved `bt_device_address`, or none (`set_device(None)`), which closes a link to the last profile's headset:
  a profile with none used to keep the last one's for the rest of the run, unsaved, and get a different answer after a restart.
  The `--serial` override keeps its device, and a load while a session runs (its own profile re-picked, the one pick allowed then) leaves the headset and its link as they are.
- **One scan finds a profile's headset** (`Headset.scan` → `find_paired`, which lists the paired devices off the main thread, then `adopt` on it).
  `adopt` makes the single paired device matching the `mindwave`/`neurosky` name filter (`headset.filter_mindwave`) the profile's headset, unless it has one, through `on_select`, which saves it to the profile;
  Settings → Device then lists the matches, or every paired device when none matches.
  A profile load, a new profile's too, scans for a profile without a headset (once Bluetooth is allowed), so with one MindWave paired every profile ends up with it saved and a restart agrees.
  A scan's result does nothing when it ends after another profile loaded, a headset was picked, another profile scan began (each moves `Headset._scan_seq`) or a session started (`session_live`):
  a launch's scan used to pick a headset under a just-started session (a "Session in progress" refusal) or open Settings in its middle.
  Settings → Device's Scan (`on_scan`) and Show diagnostics list the paired devices through `find_paired` too:
  Scan lists every paired device and lets a profile scan still running make its pick (a pick, not a Scan, keeps a late profile scan from replacing the list it came from).
- **Only Start sends the user to Settings → Device.**
  Start with no headset selected, or without the Bluetooth permission, runs `find_paired` and `adopt` itself:
  a headset then selected (the profile's own, the single MindWave, or one picked in Settings while it scanned) connects once Bluetooth is allowed;
  several MindWaves route the user to Settings → Device, where `DeviceSection.focus_device_section(message)` expands the section, scrolls it into view and shows a "pick one" banner over a list of only the matching devices;
  none gets a retry screen, with Try a demo session between Retry and Close (`SessionControls._after_scan`); a selected headset that fails to connect gets one without it.
  Its result does nothing for a Start already ended or replaced (its run is no longer `RunningSession.run`), and ends the Start (`SessionControls.cancel`) when another profile was picked while it scanned.
  An empty listing doesn't say why (nothing paired, Bluetooth off, the permission refused), so its texts, on the retry screen and in Settings → Device, name both: Bluetooth on and allowed, then the pairing.
  A pick or another profile's load answers it (`clear_picker_banner`), as a connection does (`update_device_status(connected=True)`).
- **A demo is one session's choice, never a mode** (#209): `SessionControls.start_demo`, from the card of a Start that found no headset or from Settings › Device, runs one session on the mock stream, and the next Start looks for the headset again.
  Nothing about it is saved for the profile: the mode there used to be (`use_mock`) recorded made-up sessions for a user who had forgotten it was on, so a stored one is no longer read.
  The choice travels in the run's config (`SessionConfig.demo`), which picks the stream, and `RunningSession.on_demo()` is what the screens ask while it runs.
  What marks it: the word on the graphs ([graphs](graphs.md)), its row ([storage](storage.md)), and its absence from the charts and totals ([history](history.md)).
- **The link is always to the selected headset.**
  It stays open between sessions, so `NeuroSkyStream.set_device` to another address, or to none, stops the reader first; otherwise the next Start would reuse the old headset's socket and record its session under the new headset's name.
  Every target change goes through it: a pick in Settings, a profile load, and a scan's auto-select.
  A pick of another headset is refused while a session, a demo included, runs or connects (`Headset.on_select` → `SessionControls.refused`), as a profile switch is.
  Settings' row marks rely on this: the connected headset is the selected one while `is_connected` (`Headset.state()`).

## Reader lifecycle and the BT wait

- **The MindWave serves one RFCOMM channel; a connected socket nobody drains stalls its transmitter until the headset is power-cycled.**
  So `NeuroSkyStream`'s reader lifecycle must never orphan one, and **at most one reader thread may exist**.
  That single-reader invariant is the real guarantee:
  readers share the stream's link and `_running`/`_connected`, so with two alive a late reader's connect overwrites the live one's link and its failure path kills the live session, which the epoch check cannot prevent.
  `start()` bumps `_connect_epoch`, passes it to `_read_loop(epoch)` and **returns a bool**: False (with `_last_connect_error` set) when refused, for no device or a previous reader still alive ("Previous connection is still closing").
  `stop()` sets `_stop_event`, bumps the epoch and closes the link **before** `join(_STOP_JOIN_TIMEOUT=5s)`; the close interrupts **every** blocking point:
  a connect (`RfcommLink._connect_abortable`, the Android and Linux links' base, publishes each socket as the link's `_pending` before `connect()` and checks the stop event after, so `stop()` either closes it or the reader sees the stop;
  a `BluetoothSocket.close()` from another thread aborts `connect()`);
  Android read (socket close);
  desktop `connect()`/`recv()` (`bt_links._shutdown_before_close` → `shutdown(SHUT_RDWR)` on native and PyBluez sockets: on Linux a cross-thread `close()` alone doesn't wake them);
  serial read (a `select` 0.5 s poll: a cross-thread `os.close()` doesn't wake `os.read()`);
  and the back-off sleeps (`_stop_event.wait`, Linux's busy-channel wait included).
  An aborted connect raises instead of falling through to the next method, and the superseded reader returns quietly without writing `_last_connect_error`.
  A headset-off connect chain takes ~3×7.7 s on the phone; without the abort `stop()` would block the main thread for the full join.
  If the join still times out, `stop()` **keeps** `_thread` so `start()` refuses (nulling it would let a second reader start); it joins a local copy because the session's runner and the main thread can both be in `stop()`.
  `Link.close` runs under the link's close lock (`stop()` and the exiting reader both call it).
  A late reader (epoch superseded after its connect returned) closes its link instead of adopting it, and `_last_connect_error` is cleared only after that check.
  The reader clears `_connected` on exit, so a `stop()` landing just after `_connected = True` can't leave `is_connected` stuck True with no reader (the next Start would "reuse" a dead connection).
  Every failed connect closes its socket (`_connect_abortable`): left open, it keeps the headset's only channel reserved.
  Android tries secure → insecure → `createRfcommSocket(1)`; the ch=1 fallback is called directly on the device, since through `Class.getMethod` pyjnius can't resolve its varargs overload.
  The wait is `BtWait` (`app/session/bt_wait.py`, `RunningSession.bt_wait`): `begin(run)` (from `RunningSession.connect`, on the main thread before the runner starts) checks `start()`'s result **before** entering the wait;
  then the runner's tick drives `tick(run)` while the run is CONNECTING, and `RunningSession._follow_bt_wait` acts on how the wait ended (`WaitEnd`: started, or the retry screen's message):
  the first data starts the session on the runner, its countdown armed there before the next tick reads it, and the `Connected` event shows it on main (the headset's row, then `ShownSession.show`);
  a give-up ends the run on the runner (its reader down, `KeepAwake.release`) and its `StartFailed` event undoes the start and shows the retry screen (`SessionControls.on_event`).
  A refused `start()` undoes the start's setup the same way, with the retry overlay showing `_last_connect_error` and no `bt_connect_failed` soft error (its 60 s cooldown would hide the next real failure).
  **Every BT-wait exit** (Cancel and Stop through `RunningSession.abort`, the give-ups on the runner) ends its run **before** it stops the stream, then releases the wake lock and keep-alive service (`KeepAwake.release`):
  a wait step reads `not stream._running` as a failed connect, and with its run ended no step acts on the stop.
  **A session start is one run** (#52, `SessionRun` in `app/session/session_run.py`, `RunningSession.run`):
  `SessionControls.start` opens it (`RunningSession.open`; the device scan belongs to it) and every ending drops it (`RunningSession.undo_setup`, through `SessionControls._undo()`, which every ending goes through); a callback queued for a run does nothing once it is no longer the current run.
  Its phase is what `SessionManager` doesn't know: STARTING (Start pressed, scanning or setting up), CONNECTING (the BT wait), STARTED (running or paused: `SessionManager.state` says which);
  ENDED (an ending began: a wait abandoned, a session stopped, saved or discarded; its main-thread teardown may still be queued).
  Every ending claims it first (`run.mark_ended()`, on the runner, or where a command runs without one),
  and ENDED is terminal: no later write revives the run, and only the call that marked it claims the ending (`SessionRun.mark_ended`, the only way to end a run, is a locked check-and-set).
  It holds the per-run state (the wait's windows and drops, the tick count, the pending marker, the shamatha pill's streak, the scored mark, the warnings), so a new Start begins from nothing the last one left.
  That covers the device scan's result in `SessionControls.start` and every main-thread callback queued for a run through `RunningSession.on_main_for(run, fn)`: the session's events (the `Connected` UI and audio, the exits' retry screens, the overlay text).
  Without it, a Cancel during "Scanning for MindWave…" still starts the session;
  a Cancel or active-profile delete in the frame the first data arrives leaves a zombie (noise playing, idle controls, no tick);
  and a wait exit's queued retry screen undoes the next Start.
  The runner works on its own run, and every command carries the run it was sent for.
  A Cancel waits up to 1 s for the runner; a runner stuck in a read (`read_sample` waits for the reader's lock) lets the Cancel end the run where it was sent, and once its read returns it acts on nothing for that ended run
  (`_outlived(run)`: at the tick's start, the BT wait's end, the session tick after its read).
  `SessionControls.stop` decides by `SessionManager.state`, not the run's phase, because a wait exit ends the wait before its idle UI shows and a Stop in that window must not offer to save a session that never started:
  RUNNING/PAUSED asks to stop and save;
  FINISHED (the timer ended it on the runner and its teardown is queued) is ignored, since cancelling there would stop the kept-alive headset link;
  anything else cancels the start (`SessionControls.cancel`).
  Every ending (`SessionControls._finish_ui`, a cancelled start, and a refused reader or a wait's give-up, both `StartFailed`) undoes the start's setup through the one `SessionControls._undo()`:
  program series and state via `ProgramRun.end`, the training marker, the shamatha pill, timer and session manager reset, wake lock and keep-alive service (the releases are idempotent),
  then the live graph's idle series derived again (`ProgramSettings.sync_picker`: after the reset, so the session no longer reads live).
  A program left behind would have a later simple session persist the program's series over the user's series selection.
  A kept-alive connection's start raises the same `Connected` as the wait's, at once.
  The header's start time and the graph's wall-clock axis come from `SessionManager.started_at`, not from when the queued UI ran (after a screen lock, the unlock time).
  The run is None until the first Start, so a Cancel before any Start finds no run to end.
  **Each connection gets its own windows**:
  when `BtWait.tick` sees the link drop while the reader reconnects, `_link_dropped` restarts the no-data window (the run's `signal_start`, `SIGNAL_TIMEOUT` 8 s) and the connect window (its `connect_start`, `CONNECT_TIMEOUT` 30 s).
  It also records the run's `dropped_at` (monotonic): only packets after the drop count as streaming, since a streaming headset's wait has no no-data timeout and an older packet would keep a silent socket's wait open.
  The session starts only on band data with a packet on this connection (`total > 0 and has_packets`), since the reader keeps the last band values across a reconnect.
  Restarting the windows unbounds a headset that keeps connecting and closing, so a wait ends at its third drop (`MAX_DROPS` = 2, counted by the run's `drops`: a Retry is a new Start, with none) with "keeps closing the connection";
  every wait exit that gives up (keeps closing, no data, a failed connect, the connect timeout) returns its message to `_follow_bt_wait`, which ends the run and queues its `StartFailed` (`SessionControls.on_event`);
  Under its retry screen the Session screen's label stays the headset's name (`SessionControls._undo` → `Headset.show_selected`).
  A failed connect's diagnostic travels in the `WaitEnd` and is filed by `_follow_bt_wait` after that check, so a late tick reports nothing.
  `tests/test_bt_wait_reconnect.py` replays drops and reconnects on a fake clock.
  Android reads drain what is available in one `InputStream.read(buf, 0, n)` per chunk, the buffer sized to the read (pyjnius copies the whole array both ways, so an oversized buffer is slower);
  byte-at-a-time reads would be ~4000 JNI calls/s at the 512 Hz raw rate.
  The reader thread runs at Android priority −8 (the NeuroSky SDK reader's MAX_PRIORITY), so Kivy's renderer can't starve it.
  `_log_throughput` logs `BT throughput: N B/s, N B/read, backlog high-water N B` every 30 s.
  Healthy is ≈4132 B/s (512 raw packets × 8 B + one 36 B eSense packet per second); a high-water that keeps rising means the reader is losing.
  A flat high-water tracks main-thread rendering, not the reader: the main thread holds the GIL during graph redraws, and the backlog vanishes for a screen lock while the session's runner and DB keep running.
  `app/ui/render_stats.py` measures it:
  every `ScrollableGraphWidget._redraw` is timed per `graph_id` (the drawing itself is `_draw`), and a per-frame `Clock` callback (started in `on_start`) tracks the longest gap between frames, ignoring gaps over 5 s (a suspended loop).
  Every 30 s, the cadence of `BT throughput`, a window that had redraws logs `Render: frame gap max N ms | <graph_id> Nx avg N max N ms | …`.
  High-water ≈ longest frame gap × throughput (2 KB ≈ a 0.5 s frame):
  no data is lost while throughput holds, but each long redraw is a visible UI hitch, and a cheaper `ScrollableGraphWidget._draw` is the lever (see **Graph drawing cost** in [graphs.md](graphs.md)).
  `tests/test_neurosky_lifecycle.py` covers stop-during-connect, refuse-while-alive through the real `stop()`, `start()`'s status, concurrent `stop()` and the stale-`_connected` race;
  stop waking a blocked desktop `recv` and a silent serial read;
  connect abort, the successful adopt handover and failed-attempt cleanup.
  `tests/test_bt_wait_abort.py` covers the watcher-before-stream order on Cancel, Stop and a failed connect, the failed-connect wake-lock release, the refused-start path, and `__init__` defining the wait state.

## Diagnostic tools (`tools/`)

- `bt_test.py` — minimal raw RFCOMM + ThinkGear parser for connection debugging, with no Kivy and no threads.
  Usage: `python tools/bt_test.py [MAC] [seconds]` (default 30 s).
  It prints only the ~1 Hz packets (printing all 512 raw-wave packets/s stalls the reader and fakes dropouts) and ends with the single-byte codes the device actually sent (e.g. whether battery 0x01 ever appears).
- `ble_battery_scan.py` — BLE GATT service enumerator (requires `bleak`).
  MindWave Mobile 2 doesn't expose BLE on Linux/Android (iOS only).
