# Session programs

Ordered timed segments: the model, how a program drives the live graph's series, and its Settings and session-screen controls.
Hard rules are summarized under **Invariants** in [CLAUDE.md](../../CLAUDE.md); this file holds how the subsystem works and why.

## Model and storage

- **Session Program** (`app/session/session_program.py`): headless model.
  `SessionProgram` holds an ordered list of segments (minutes, formula, target, end cue, feedback source);
  it exposes `total_seconds`, `segment_at(elapsed)`, `boundaries` and `threshold_steps(sample_rate)` (`(start_tick, target)` tuples in tick-index space, for the graph).
  Settings → Timer has a **Simple | Program** toggle;
  Program mode shows a segment editor (add/delete rows, formula picker with built-ins + saved custom formulas, target, end cue, feedback) and a saved-programs library (save by name, load by tap, delete).
- `ProgramSettings` (`app/ui/program_settings.py`, the app's `_program_settings`) holds what Settings → Timer edits: `mode` (`simple`/`program`), the editor's `segments` and its `name`.
  They persist per user as `timer_mode` and `session_program_name` (flat KV) and `session_program` (JSON), and are restored on profile load;
  the name shows in Settings through `ProgramEditor.show(segments, name)` and in the Session screen's duration picker.
- The `sessions.session_program` column stores the JSON segments of the program each session started with (`ProgramRun.segments_json`; empty when none ran).
  The saved-programs library uses `get/add/update/remove_saved_program` in `DatabaseManager` (a JSON list in the user-settings KV store under `user_{id}_saved_programs`).
  Program Save keeps names unique (`SavedNames.save_unique`, as saved formulas do): an existing name is overwritten after a confirmation;
  a load and a save show the name in the name field, so the next save goes to the same record.

## Live series

- **Program shows EXACTLY its metric set, the whole session.**
  The live graph catalog (`graph_kinds.METRICS_COLORS`/`METRICS_SCALES`, `series_names.SERIES_NAMES`) carries `"meditation_score"` (colour `C.MED_SCORE`, scale 100, label `"Meditation"`), so a "Meditation" segment is plottable;
  it defaults to **hidden** (the first-run `FIRST_RUN_LIVE_SERIES`, through `GraphSeries.restore`'s `key in sel`).
  It also carries **three** program-custom lines, `PROGRAM_FORMULA_KEYS = ("program_formula","program_formula_2","program_formula_3")` (colours `C.PROGRAM`/`C.PROGRAM2`/`C.PROGRAM3`, scale 200), one per **distinct** custom formula in a program.
  `program_plan(prog)` (`app/session/session_program.py`, with `PROGRAM_FORMULA_KEYS`) returns `(program_keys, custom_slots, segment_keys)`:
  the set of series to show, the `(slot_key, custom_dict)` for each distinct custom (capped at 3), and the metric key each segment drives (a built-in key or its custom's slot).
  The set is exactly the segments' keys, so a segment with no formula (a record from outside the editor) shows the Shamatha line it drives, and a program always shows at least one line.
  A custom formula or name that isn't text, from such a record, is read as a formula that doesn't compile, so every reader of a program gets a plan.
  `runnable_plan(prog)` is that plan as a session runs it: a custom formula that doesn't compile (`compile_formula` gives it no evaluator) gets no line, and its segments drive, show and are scored on `shamatha_score`.
  A slot nothing computes is absent from `metrics` and would read 0 → constant max noise; Settings → Custom Formula's Save refuses such a formula, but one saved before it can still be in a program.
  The plan keeps `program_plan`'s keys as `planned_keys`: older builds scored such a formula on its own slot, and the what-if replay reads their sessions by them ([session-detail](session-detail.md)).
  `ProgramRun.begin` names the plan's `unrunnable` formulas in a popup (`info`, the app's `_info_popup`), a frame later so the start finishes its setup first:
  it stays until read, as a meditator who pressed Start may not be looking.
  `ProgramRun` (`app/session/program_run.py`, `RunningSession.program_run`) holds the running program: `active` from the start's `begin(run, prog, feedback_ids, name)` until `end()`.
  `begin` shows and marks EXACTLY the runnable plan's keys (its `ProgramShown` event: `ShownSession` runs `show_program_series(graph, plan)`, which hides the rest), arms one persistent evaluator per custom that compiles into `formula_evs[slot]`, and stores each segment's metric key.
  Each program line is shown the **whole** program and evaluated every tick (`tick` runs `formula_evs` into `metrics[slot]` through `custom_formula.evaluate_series`, as the Settings formulas are).
  `_enter_segment` repoints audio, goal and marker to the segment's key (a built-in key or a program slot);
  its `SegmentStarted` event only relabels and shows a custom segment's line and moves the `»` marker (a built-in segment touches no visibility).
  `end`'s `ProgramDropped` resets all program-slot labels, force-hides all `PROGRAM_FORMULA_KEYS` and clears the mark;
  every ending then derives the live graph's idle series again (`SessionControls._undo` → `SessionSettings.teardown` → `ProgramSettings.sync_picker`): the loaded program's preview in program mode, else the saved selection.
  A program's set on the live graph, and its mark, have two writers, the running program and that idle derivation (`refresh_live_series`, `GraphSeries.apply_saved`, also run at Start before `begin`);
  the idle one does nothing while a session runs or connects: the session owns the graph, a re-pick of the active profile included.
- `PROGRAM_FORMULA_KEYS` stay out of persistence, so they never leak into `graph_series_*`:
  `GraphSeries.persist` (which `_save_user_settings` runs through `persist_all`) filters them out, and `GraphSeries.restore`/`apply_saved` force-hide them.
  `GraphSeries.present_picker` lists one (as `Program: <name>`) on the live graph **only while the running program computes it**: marked, while the session runs or connects.
  It lists one on the session detail's metrics graph too, while it shows a program session's lines (the graph's `program_keys`, [session-detail](session-detail.md)).
  Idle preview (`ProgramSettings.refresh_live_series`, run by `sync_picker` on a mode change, a program edit, entering the Session screen, a profile load and every session ending;
  not while a session runs or connects): in program mode with a runnable program (`governs_live_series`, the program the next Start runs) it shows the program's set via `show_program_series` before Start;
  otherwise `GraphSeries.apply_saved` restores the user's saved selection.
  Either way it then puts the next Start's threshold in force, drawn as the idle line (`SessionControls.show_next_threshold`): the program's first segment target, else the Settings value ([metrics-scoring](metrics-scoring.md#scoring)).
  A graph marked with a program's lines (`program_keys`: a running program's, the idle preview's) skips `persist`, so a program's visible set never overwrites the saved manual selection:
  Settings → Timer can go back to simple during a program session while the graph still shows the program's set.
  The detail's metrics graph skips `persist` the same way while it shows a program session's lines.
- Legend "training now" marker: `LegendBar.set_items(items, active_text=None)` bolds the matching item and prefixes it with `"» "` (geometric triangles render as tofu in this Kivy/Roboto build).
  `LiveSessionScreen.set_training_series(key)` passes the active key to the legend (the line's colouring comes per point with the tick's scored key, [graphs](graphs.md));
  `ProgramRun`'s `SegmentStarted` sets it at each segment boundary crossing, and `SessionControls._start` and `SessionControls._undo` clear it (`None`).

## Settings and pickers

- Settings Timer / Program swap: `TimerSection._mode_box` holds either `_simple`, a line saying that a simple session's length is set beside Start, or the program editor's box (`TimerSection.editor`, a `ProgramEditor` in `settings_sections/program_editor.py`); the other is detached from the tree.
  The editor's Loaded line shows `"Loaded: <name>"` (`ProgramEditor.show_name`) for the program loaded (`ProgramEditor.show(segments, name)`, which rebuilds the rows and reports nothing) or just saved.
  The rows are one `SegmentRow` each, in insertion order, top to bottom: its values (minutes, metric, target, end cue, feedback) and `segment()`, the segment as a program stores it.
  The segments are a table: one line of column names (`_column_header`), then a line per segment, its values as text over one button (`SegmentRow`) beside the shared delete button; the header and the rows build their columns by one function (`_columns`, shares in `_COLUMNS`), so each name sits over its values.
  Five fields and a delete button at the touch floor left each field under 48 dp on a 360 dp phone; text needs less, and the columns hold their names and the built-in values at the largest text size.
  A tap on a segment opens its fields in a `SegmentDialog`: Done puts them in its row (`SegmentRow.put`, which reports the edit), any other close leaves the row as it was.
  The header, the rows and the Total line come with the first row and go with the last (`ProgramEditor._show_rows`); with none, one line says "No segments yet: add one below.", over + Add Segment (design rule 22).
  Saved Programs, like Settings › Custom Formula's Saved Formulas, is a `common.SavedList`: a row per entry, or with none a line saying what puts one there.
- A simple session's length has one control, the Session screen's duration picker (`DurationPicker`, `session_sections/duration_picker.py`): quick picks, Free, Programs, and a slider with −/+ for any length up to 2 h.
  A pick goes to `ProgramSettings.on_duration(minutes)` (None: no timer), which stores `timer_minutes` and `timer_enabled`, the profile's settings with no widget of their own, and leaves program mode.
  `ProgramSettings.sync_picker` shows on its button what the next Start runs: a large `"P"` in program mode with a loaded program, else the duration.
  It re-syncs on entering the Session screen, on profile load and on each mode change, program load or duration pick.
  The duration popup's `"Programs…"` button (`"Program: <name>"` once one is loaded, filled while it is what a Start runs) lists the saved programs, the loaded one highlighted, and loads the one picked (`ProgramSettings.on_load`);
  `DurationPicker.set_programs(programs, current_name)` gives it the list and the name.
- Per-segment **feedback source picker** (issue #10): each segment row has a "Feedback" column, a picker with Default / Rain / Tone / Custom file.
  "Default" inherits the global Settings → Audio selection.
  The source switches at each segment boundary via `set_active_feedback` (setVolume-only, tick-/lock-safe).
  See [audio.md](audio.md) for the engine architecture.
