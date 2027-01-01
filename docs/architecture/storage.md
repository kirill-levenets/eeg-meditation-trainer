# Storage, settings and backup

SQLite storage and its write lock, DB paths and migrations, the per-user settings registry, and backup/restore (desktop and Android SAF).
Hard rules are summarized under **Invariants** in [CLAUDE.md](../../CLAUDE.md); this file holds how the subsystem works and why.

## Database

- **Storage** (`app/storage/database.py`): SQLite with automatic schema migration.
  Each table's columns are listed once (`_SESSION_COLUMNS`: column and SQL type; `_METRIC_COLUMNS` also the tick key it is written from and its default), and the table's CREATE, the migration that adds a column an older database lacks and the inserts are built from that list;
  the indexes are made after the migration, since an index on a column the migration adds can't come before it.
  A demo session's row has `is_demo` (#209), written at its first checkpoint like its name and never changed after it.
  The migration that adds the column marks the demo sessions recorded before it (`_mark_old_demos`) by the name the app gave them, their own start and "Demo" (or "Mock", before #189), once, so a name typed later marks nothing;
  a name its user gave a headset is left out, since that headset's sessions have it too.
  One renamed before the update, or from before sessions had names, can't be told from a headset's session and stays one.
  The marked ones leave the sets they share with a headset's sessions (`SetStore.part_demos`).
  The column and its marks are one transaction: a launch cut short between them would leave a column no later launch fills.
  A session row and its ticks are written by `checkpoint_session` alone: its insert writes every column, its update the stats and the fields the row carries, never the profile, name or start.
  Stores sessions, per-tick metrics timeseries, user profiles and per-user settings.
  A session row carries `session_name`, `time_shamatha_90`, the metric it was scored on (`score_metric_key`/`score_metric_name`/`avg_score`, #51) and the targets in force, in order, as JSON (`score_targets`, #83);
  each metrics row carries what its tick was scored on (`score_key`/`score_value`/`score_target`, #83; NULL in older rows).
  `create_user` raises `UserExistsError` on duplicate name; `find_user_by_name` looks up by exact (case-sensitive) name.
  Per-user settings are a flat KV store (`set_user_setting`/`get_user_setting`, key = `user_{id}_{key}`);
  `set_user_json_setting`/`get_user_json_setting` wrap a value as JSON in one key (the pattern used by `saved_formulas`, and by per-graph series / active-formula lists).
  `set_settings` writes several keys in one transaction, those in `drop=` deleted in it; `set_user_settings` is it for one user's.
  Every query goes through the self-healing `_conn` **property** (backing `_conn_obj`), so no read/write path can deref a `None` connection:
  a connection closed while the app still runs is reopened (lock-guarded);
  once `mark_shutting_down()` is set it returns a **null connection** (`_NULL_CONN`) that swallows writes and returns no rows, so late access from any path (reads, writes, the session's runner) is a **benign no-op**
  — never a crash, never a reopen that resurrects a closed process or clobbers a freshly-restored DB.
  `on_stop` and `_do_restore_and_restart` both `mark_shutting_down()` before `close()`.
  `delete_user` **purges** the user's metrics, sessions and `user_{id}_*` settings explicitly, in order:
  FKs are declared but not enforced (no `PRAGMA foreign_keys`/cascade), and its sessions, metrics and settings rows would otherwise stay orphaned.
  The settings go by GLOB, not LIKE, so the literal `_` in the key prefix isn't a wildcard.
  The confirm (`ProfileSection._confirm_delete`) states the profile's session count and that they are deleted with it.
- **Labels** (#161, `app/storage/labels.py`, the database's `labels`, a `LabelStore`): `labels(id, user_id, name)` and `session_labels(session_id, label_id)`, created with the other tables (`CREATE TABLE IF NOT EXISTS` at every open, so an older database gets them).
  Names are matched without case in Python (`casefold`), as SQLite's NOCASE folds only ASCII: `create` returns the profile's label of that name in any case, and `rename` refuses a name another label has.
  Every write goes through `_write()`; `delete_sessions` and `delete_user` drop the links and labels in their own transaction (`forget_sessions`, `forget_user`), as FKs aren't enforced.
  The free-text `tags` column, which the app no longer writes, became labels once per database (`import_tags`, the last migration step, on the opening connection like the others): split at commas, trimmed, each name once whatever its case;
  a session of no profile keeps its tags, since no list shows it and a label belongs to a profile;
  the `labels_from_tags` app setting marks it done, so a label deleted later doesn't come back from the tags it was made from, and a restored older backup gets its own import on its first open.
- **Session sets** (#162, `app/storage/session_sets.py`, the database's `sets`, a `SetStore`): `session_sets(id, user_id, name)` and `set_members(session_id PRIMARY KEY, set_id)`, so a session is in at most one set;
  created with the other tables at every open, as labels are, so an older database or a restored backup gets them.
  `combine(user_id, ids)` makes one set of the sessions and of every session of the sets they are in: the oldest of those sets, its name kept, else a new one.
  `SetsFlow.combine` refuses demo sessions together with a headset's: a set's totals add its sessions up.
  `rename` stores the name stripped (empty: its page is titled with the derived `<start> - N sessions`); `ungroup` drops the set and keeps its sessions.
  A set never keeps fewer than two sessions: `remove`, `delete_sessions` and `delete_user` go through `forget_sessions` / `forget_user` in their own transaction, which ungroup a set left with one.
  `HistoryFlow.sessions_for_view` puts each session's `set_id` on its row, and History builds the sets from those rows ([history](history.md)).
- The DB opens with `check_same_thread=False` so the session's runner can write metric batches — and that shared connection is why **every runtime write goes through `DatabaseManager._write()`**:
  one transaction at a time under `_write_lock` (RLock), commit on success, rollback on error.
  Without it the UI thread's commit could end the runner's checkpoint transaction mid-batch, raise "cannot commit - no transaction is active" into a UI callback, or drop a batch.
  The null connection has a no-op `rollback`.
  `tests/test_database_write_lock.py` covers blocking, a two-thread race with exact row counts, and rollback.
- Android DB path always uses `app_storage_path()` (not `/sdcard`) for a stable path across launches; a DB left in `/sdcard/EEGMeditation/` is copied over when the new path has none yet.
- Desktop DB path resolves to platform user-data folder: Linux `${XDG_DATA_HOME:-~/.local/share}/EEGMeditation/`, Windows `%APPDATA%\EEGMeditation\`, macOS `~/Library/Application Support/EEGMeditation/`.
  One-time migration copies any pre-existing DB from next-to-binary or project root; the old file is left in place for manual rollback.
- DB migrations (Android `/sdcard → app_storage_path` and desktop legacy → user-folder) surface failures via `crash_handler.queue_pre_app_error(label, detail)`:
  `EEGMeditationApp.on_start()` replays them (`flush_pre_app_errors`) through `report_soft_error`.
  **Project policy:** never `except (PermissionError, OSError): pass` — surface a diagnostic instead.

## Per-user settings

- **Per-user settings registry** (`app/settings/registry.py`):
  each scalar per-user setting is declared once as a `Setting(key, default, parse, serialize, get, set, settle=False)` descriptor, made with `kept` (another object holds the value) or `held` (the store holds it).
  **Each is defined by what holds or changes it**, in its `settings()`:
  `SoundSources` (the feedback and reward sources and their paths, the timer sound), `ProgramSettings` (the timer's enable and minutes), `AudioMetric` (the audio metric and its formula slot), `HistoryFlow` (the History view, calendar or bars), `GraphSet` (the line width, the saved graph zoom);
  the settings no other owner reads or changes are the app's: the threshold, declared in `_register_settings` itself, and the alert toggles, fold states and display settings: rotation, marker hotkey, stats view, theme, text size, line colours (`_alert_settings`, `_fold_settings`, `_display_settings`).
  `EEGMeditationApp._register_settings()` hands them all to `UserSettings.register` (`app/ui/user_settings.py`) once, in `build()`, after the screens exist and BEFORE any user load, so each kept default is snapshotted from the app's constructed initial state;
  a load applies them in that order, which matters only within a pair that reads each other (a sound source and its path, the formula slot and the audio metric).
  They are the threshold, audio metric/index, feedback+reward source/path, alert toggles, timer enable/minutes/sound, the program Start runs, line width and colours, graph zoom, stats mode, on a desktop the rotation and the marker hotkey, the History view, the fold states (History chart, What-if, band power, time at levels), **theme** and text size.
  `SettingsStore.load(uid)` applies each setting as its parsed stored value **or its default when absent/invalid**
  — it ALWAYS applies a value, so a fresh/partial user can never inherit the previously-active user's in-memory value.
  `save(uid)` serializes all in **one transaction** (`DatabaseManager.set_user_settings`, one `executemany` + commit, not one commit per key); `persist(uid, key)` writes one key immediately (change-callback path), suppressed while loading.
  **The store holds a setting's value** when its descriptor has no `get` (`get=None`): the store's copy is the only one while the profile is active;
  `set` applies it (its consumers and its widget, idempotent), and `SettingsStore.change(key, value)` is its one change path.
  `UserSettings.change(key, value)` is what a widget's hook calls (a flow: `ctx.change_setting`): the store holds and applies the value, then it is persisted at once or, for a continuous input (`settle=True`: a slider, typing), once it settles.
  A setting its widget holds is persisted after the widget changed it, through `UserSettings.changed(key)` (a flow: `ctx.setting_changed`; the stats view: the Session screen's stats strip's `on_mode` hook), at once or, with `settle=True` (the threshold slider), once it settles;
  never by saving every setting.
  Readers ask the store (`value(key)`), from any thread; save and persist write the held value, never a widget's.
  The store holds every setting that had two copies kept in step by hand (a consumer and its widget, or an app field and its widget):
  the three alert toggles, the line width (persisted once a drag settles), the rotation, the feedback and reward sources and their paths, the timer sound (once typing settles), the timer's enable and minutes (the Session screen's duration picker shows them).
  A setting with one holder elsewhere keeps its `get`, since there is no second copy to keep in step:
  the theme, text size and line colours (their globals, with listeners), the fold states (their widgets), the graph zoom (the live graph);
  the stats view and the marker hotkey (their widgets).
  A profile's load must not change a running session: re-picking the active profile is allowed mid-session and reloads every setting.
  A running session reads none of them: it runs on the `SessionConfig` its Start read ([session](session.md#state-machine-and-tick)), so a loaded timer length or end sound is the next session's;
  a running program's threshold is guarded (`SessionControls.apply_threshold`).
  The audio metric and its formula slot are held too (`AudioMetric.settings`: a stored program slot heals to the baseline at load, an out-of-range slot clamps);
  behind controllers that can refuse a change while a session runs and show the one in force again (`AudioMetric.show`).
  The threshold keeps its slider as the one holder of the stored value (the value in force is `SessionControls.put_threshold_in_force`'s).
  `UserSettings` writes one key (the store reads the live value), logs it, and turns a `sqlite3.Error` into a soft error (the value stays applied; the next batch save retries it);
  a setting with `settle=True` waits on `UserSettings.after_settle(key, …)`:
  a per-name Kivy `Clock` trigger restarted on every change (`UserSettings.SETTLE_S` = 0.5 s), so a drag is one write, not one fsync per step on the UI thread.
  Nothing is written while a profile's settings load (`UserSettings.loading()`, around the store's load and the aggregates'), so the values a load applies are not written back.
  The app's `_load_user_settings`/`_save_user_settings` order a profile's load and save: the store's (`UserSettings.load`/`save`), then
  the **aggregates** (custom formulas, saved formulas, per-graph series) with their own handling (`FormulaSettings`, `GraphSeries`).
  Programs are written as they are edited (`db.programs`, [programs](programs.md#model-and-storage)); a load first converts a profile from before they had ids.
  **Theme is per-user** (its descriptor, `get=C.theme_name`/`set=C.set_theme`);
  the global `theme` key (`theme_seed(db)`), left from before themes were per-user and no longer written, is only the default for a profile with no theme of its own;
  `build()` builds the UI in `startup_theme(db)` (`app/ui/startup.py`) — the startup profile's theme, else that seed — so the profile load applies the theme already showing (a no-op);
  the text size starts the same way (`startup_text_size`).
  Both are `startup_value(db, setting)`: the startup profile's value read as `SettingsStore.load` reads it (`stored_value`: the stored value if present and valid, else the default).
  The theme setting (`theme_setting(seed)`) rejects an unknown stored name, so it loads the seed: `set_theme` ignores an unknown name, which would keep the previous profile's palette.
  Codecs: `BOOL/INT/FLOAT/STR` (parse, serialize) pairs.
  Values live in the `app_settings` KV table (via `get/set_user_setting`) — normalizing that table is a deliberate deferred follow-up.
- `_flush_on_leave`, from `on_pause()` (Android) and `on_stop()`, saves the settings and unsaved notes and checkpoints a running session, so they persist when the OS kills a backgrounded app; both skip it while `_restoring`.
  `on_pause()` always returns `True` — per Kivy docs, returning `False` stops the app rather than "refusing to pause".

### What the user typed

Programs, saved formulas, the formulas in use and the headset names are JSON values the user made by hand, which nothing can make again (`app/storage/damaged.py`, #198).

- A damaged one is read as far as it can be: `readable(raw, kind, keep)` gives what `keep` leaves of it and whether that isn't all.
  Every read goes through it, so a damaged item stops no profile's load and costs no other item.
  Damaged is what the app can't take: another kind of value, a text with half a character in it (Kivy can't draw one), a slot's formula that doesn't compile, which the slot would drop.
  A program's segment is read the same way: a damaged formula or sound of it counts as none chosen, a damaged name of its formula as no name, and one whose length can't be read is dropped.
- At a profile's load, before anything saves, `DatabaseManager.set_damaged_aside(user_id)` moves a value that can't be read whole to a setting of its own, `unreadable_` and its key, and stores what can be read in its place, in one transaction.
  Programs do the same in their own conversion (`ProgramStore.convert`, [programs](programs.md#model-and-storage)).
- `_load_user_settings_inner` names all of them in one report: `report_soft_error` drops a second one while the first's dialog is open, and a value moved aside is not found again.
- What the user only ticks (`graph_series_*`, `band_breakdown_view`) is made again by a tap: a damaged one counts as none stored (`get_json_setting` gives its default for a value of another kind).

## Backup and restore

- **DB backup/restore** (`app/storage/backup.py`):
  **`online_backup_to_tempfile(db)` writes SQLite's online `Connection.backup()` (transaction-safe) to a temp `.db` beside the live DB (internal storage) and returns its path;
  callers byte-copy or stream it out, then delete it**
  — SQLite returns `SQLITE_CANTOPEN` ("unable to open database file") if asked to open/lock a DB directly on Android FUSE storage (`/sdcard`) or a `content://` URI, so the destination is never opened by SQLite.
  `make_backup(db, path)` wraps it + `copy_file_atomic` (desktop / real filesystem paths), and refuses a target that resolves to the live DB (the desktop save picker opens in the DB folder;
  `os.replace` would leave the open connection writing to the swapped-out file).
  `validate_backup` checks for the `users` and `sessions` tables;
  `restore_backup` validates, `copy_file_atomic`s, then removes the replaced DB's `-wal`/`-shm` so SQLite can't replay them onto the restored file.
  A `backup()` on the shut-down DB raises `sqlite3.OperationalError` (a silent no-op would write an EMPTY backup the user later restores).
  **Every app file copy goes through `app/storage/fileops.copy_file_atomic(src, dst)`**
  — bytes and mode, no extended attributes, into a temp file beside `dst`, fsync, `os.replace` (so `dst` is untouched or complete) — never `shutil.copy2`
  (a file the app writes itself, such as a generated sound, takes the same path through `write_file_atomic(dst, write)`):
  in Android app storage copying the SELinux label raises EACCES *after* the data is written, which the phone's Python 3.11 `shutil` doesn't ignore (3.12 does), so a copy that succeeded reports failure (#63).
  The same EACCES is the harmless Kivy `Error when copying logo directory` on the first launch after an install.
  `discard_file(path)` is the shared remove-and-log for temp/leftover files.
  Custom sound files come in through the Storage Access Framework too: `android_saf.import_document` copies a picked document into app storage ([audio](audio.md#engine)).
- The Settings → Data backup flow around it (the pickers, the copy on a worker thread, the confirmation, the replace) is `BackupFlow` in `app/ui/backup_flow.py`, which reaches the app only through what `_build_flows` gives it:
  the app context (the DB, the settings flush, the session guard, the popups), the Settings screen, the checkpoint, and `on_db_replaced`, where the app sets `_restoring` and shows the relaunch popup.
  **Android uses the Storage Access Framework** (`app/storage/android_saf.py`), not a hardcoded path
  — scoped storage (targetSdk 30+) forbids direct `/sdcard` writes:
  `WRITE_EXTERNAL_STORAGE` no longer grants them.
  `buildozer.spec` declares it and `READ_EXTERNAL_STORAGE` only up to API 28, for the MediaStore exports to Documents before Android 10, which don't work yet (`android_share`, #204; the app never asks for it at runtime),
  and no all-files access (`MANAGE_EXTERNAL_STORAGE`), which Google Play reviews; `tests/test_android_manifest.py` holds both.
  Backup:
  `_run_backup_saf` → SAF `ACTION_CREATE_DOCUMENT` save dialog (user picks location) → `online_backup_to_tempfile` → `android_saf.write_file_to_uri` streams the temp through the returned `content://` URI via `ContentResolver.openOutputStream`.
  Restore: `_run_restore_saf` → SAF `ACTION_OPEN_DOCUMENT` → `android_saf.read_uri_to_file` streams the picked file to an internal temp `_restore_candidate.db` (`FileUtils.copy`, API 29+) → normal validate + restore;
  `_confirm_restore(path, discard_after=True)` deletes that temp on every exit (invalid file, Cancel, after the restore), a failed read deletes the partial one, and a desktop user's own picked file is never deleted.
  No storage permission, survives uninstall, works API 29→34+.
  `android_saf` routes results via a request-code registry bound once to `android.activity.on_activity_result`; all pyjnius imports are function-local so it imports cleanly off-Android.
  The desktop backup worker catches `(OSError, sqlite3.Error)`;
  the SAF workers catch broadly (pyjnius boundary); both `report_soft_error`.
  Desktop uses `ThemedFileChooser` (a Kivy `FileChooserListView`) save/open popups (`popups.file_dialog`), which start in the user's Documents (`fileops.user_documents`).
  The system says where that folder is and what it is called (`fileops.documents_folder`): `user-dirs.dirs` on Linux, which names it in the user's language (read as the desktop reads it, an edited file too: its last usable line, a comment after it left out), the shell on Windows, where OneDrive may have moved it.
  The database's own folder is hidden from a chooser on Linux, so while other databases lie there (`backup.other_databases`: backups saved when the chooser started there) the restore chooser has a button that shows it.
  **The database in use is never a backup of itself**: the chooser doesn't list it, `_confirm_restore` refuses it with a message, and `restore_backup` raises on it, by the file and not its name (`backup.is_live_database`: a link to it too).
  Restore **refuses to run while a session is active**
  — running, paused, OR still in the BT-connect wait (`RunningSession.live()`: state RUNNING/PAUSED, or the run CONNECTING; the same window `Profiles.on_delete` discards on active-profile delete).
  Checked at `BackupFlow.on_restore_pressed` and again in `_do_restore_and_restart` (the DB shutdown would silently drop the session).
  `_confirm_restore` validates the file before its confirm;
  `_do_restore_and_restart` `mark_shutting_down()`s + closes the live DB, and `restore_backup` copies the file over `APP.DB_PATH`;
  then the app force-restarts via the "Please relaunch" popup (`_show_relaunch_popup`, re-shown from `on_resume` if Android resumes the process instead of killing it) → `App.stop()`:
  in-memory caches reference the old DB, so a restart is simpler.
  A close or copy failure there surfaces `report_soft_error` and calls `DatabaseManager.reopen()`, which clears the shutting-down latch and reconnects the **same** object:
  the settings store and every other holder keep a live reference, where a new manager would leave them on the null connection and silently drop every later settings write.
  **Mid-session backup freshness (#30):** `BackupFlow.on_backup_pressed` calls `_save_user_settings()` (main thread) before dispatching to the SAF/desktop worker, so a backup taken mid-session isn't a stale pause/stop snapshot;
  every scalar per-user setting also persists on change ([Per-user settings](#per-user-settings)), so they survive an Android force-kill too.
  `_save_user_settings` catches `sqlite3.Error` and reports a soft error: it runs from UI callbacks (backup, pause, profile switch), where an escaping error would open the fatal dialog, and a failed flush doesn't abort the backup.
  It **never touches the session's timer** (`RunningSession.timer`):
  a running session — especially a program, which force-enables the timer and seeds its countdown from the program total — OWNS it, and re-applying the Settings timer widgets on a pause/backup flush would kill or shift its auto-stop.
  A Start reads enabled, duration and the end sound into the session's config, so nothing needs an idle sync.
  Both backup workers checkpoint a running session first (`RunningSession.checkpoint_or_report` → `SessionRecorder.checkpoint`, see [session](session.md#persistence)), so a mid-session backup holds it as of the backup.
  The restore confirm (`ctx.confirm`) states it replaces the **entire DB**, with the profile and session counts from `get_record_counts()`.
  Both backup paths end in `_report_backup_saved(saved)`: a toast, the section's status line and a log line, each naming the file, on a line of its own under its folder (`formatting.format_path`; on Android the name its provider gives, `android_saf.query_display_name`).
  What a backup leaves out ("Custom sound files are not included in a backup.") stands over the buttons (`settings_sections.backup.SOUND_NOTE`) and in the restore confirm.
  The suggested file name is `ctx.file_name("backup", now, "db")` ([the names of exported files](#exports-to-shared-storage)).
  Missing custom sound files are reported by **one** `SoundSources.warn_missing(feedback_sources, timer_path)` report at session start and from both Test buttons:
  a second `report_soft_error` while the first's dialog is pending is dropped.
  The Test buttons pass `force=True` (user-initiated, like Show diagnostics):
  the label's 60 s cooldown after a session-start report can't hide the file the user just tested, so `play_timer_sound`'s fallback to the default gong is never silent.

## Exports to shared storage

- Every file the user takes out of the app is named by `file_names.file_name(what, user, when, ext)` → `eeg_<what>_<profile>_<YYYY-MM-DD_HH-MM>.<ext>`, for the active profile `AppContext.file_name`, so a file still says whose and when once it has left the app:
  a session's CSV, alone or in a ZIP, `eeg_session_…` with its start, a set's ZIP `eeg_set_…` with its first session's start (`ShareFlow`);
  a selection's `eeg_sessions_…`, the formulas `eeg_formulas_…` and a backup `eeg_backup_…` with the time of the export.
  The profile comes before the time, so a narrow name field still shows it; path separators, whitespace and FAT-illegal characters become `_`, and a profile with nothing left of its name gets a short hash of its id.
  A name the user types keeps its words apart (`typed_name`, any white space being one space), and one with nothing left is the name offered.
  A minute is the finest a name tells, so a name that is taken is numbered as Android numbers it, "name (1).csv" (`free_name`, `free_path`): a ZIP's entries, the ZIP itself, a desktop copy and a desktop backup.
- A file the user exports to open elsewhere (shared sessions on Android, the saved formulas) goes through `android_share.copy_to_documents(private_path, display_name=…)`.
  It gives back a `SavedFile` (`place`, as the user finds it, and on Android `uri`, its `content://` address, which `send_to_app` hands to another app):
  on Android through MediaStore into `Documents/EEGMeditation/`, which needs no storage permission from Android 10 on; on desktop a copy into `EEGMeditation/` in the user's Documents (`fileops.documents_folder`), numbered when the name is taken.
  On Android it creates the MediaStore entry (`_create_entry`), then writes the file into it through the same stream writer a backup uses (`android_saf.write_file_to_uri`).
  MediaStore keeps a file already there and stores a clashing name as "name (1)", so the helper reads the stored name back (`_stored_name`) and gives that path for the export's message;
  a failed read-back returns the requested name, since the file is written.
  Shared sessions go through `move_to_documents`, which then removes the private copy; a copy that failed leaves it, and their message names it.
  The formula export removes its private file either way.
