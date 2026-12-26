# Session programs

Ordered timed segments: the model, where they are kept, how a program drives the live graph's series, what picks the one Start runs, and its page.
Hard rules are summarized under **Invariants** in [CLAUDE.md](../../CLAUDE.md); this file holds how the subsystem works and why.

## Model and storage

- **Session Program** (`app/session/session_program.py`): headless model.
  `SessionProgram` holds an ordered list of segments (minutes, formula, target, end cue, feedback source);
  it exposes `total_seconds`, `segment_at(elapsed)`, `boundaries` and `threshold_steps(sample_rate)` (`(start_tick, target)` tuples in tick-index space, for the graph).
- `ProgramStore` (`app/storage/programs.py`, `db.programs`) keeps a profile's programs, each `{id, name, segments}`, as one JSON list in its settings (`saved_programs`), in the order the user sees them.
  There is one copy of a program, the one listed: what Settings edited used to be a second one, which Start ran and the list didn't show (#195).
  A program is known by its id, so a rename keeps Start's choice; names are unique all the same (`free_name` numbers a taken one), as the user tells programs apart by them.
  New and Duplicate stop at `MAX_PROGRAMS`; the conversion and an Undo may pass it, as they drop nothing.
- `convert(user_id)` runs at every load of a profile and finds something to do once:
  the profile was last used before programs had ids (after an update, or in a restored backup).
  Every program gets an id, and the copy Settings edited, which Start ran, becomes a program of its own unless it is what its saved one holds:
  "Evening sit (edited)" beside "Evening sit", or its own name, or "My program" for one never named.
  Start keeps running it if Program mode was on, and the old keys (`timer_mode`, `session_program`, `session_program_name`) go in the same transaction.
- A damaged record stops no load: a read gives a program's missing parts and a repeated id a new one, and drops a segment with no length and a sound that isn't a text.
  A list that can't be read, or holds something that is no record, is moved aside by `convert` before the next save would write over it, and reported ([storage](storage.md#what-the-user-typed)).
- What Start runs is `ProgramSettings`' (`app/ui/program_settings.py`, the app's `_program_settings`):
  three settings the store holds, `timer_enabled`, `timer_minutes` and `start_program` (a program's id, "" for the timer).
  `start_program()` gives the program, None for a timer: an id whose program is gone, or has nothing to run, leaves the timer.
  What says so on screen (the picker, the list's and the page's mark, a delete's toast) asks it too, never the stored id.
- The `sessions.session_program` column stores the JSON segments of the program each session started with (`ProgramRun.segments_json`; empty when none ran), so an edit or a delete changes no past session and none that is running.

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
  An ended session keeps the graph (#198): its lines, their labels and the mark stay until it leaves the Session screen (a Start, another profile, its delete, an idle threshold change),
  as a line of what Start runs next was not recorded and would lie at 0 for the whole session (`add_point` stores 0 for a metric a tick doesn't have).
  `ShownSession.clear`, which takes it off, has the idle series derived at once: the preview of the program the next Start runs, else the saved selection.
  A start that never became a session has emptied the graph, so its undo derives them (`SessionControls._undo` → `SessionSettings.teardown` → `ProgramSettings.sync_picker`).
  A program's set on the live graph, and its mark, have two writers, the running program and that idle derivation (`refresh_live_series`, `GraphSeries.show_next_start`, also run at Start before `begin`);
  the idle one does nothing while the graph is a session's (`ctx.session.on_graph()`: it runs or connects, or has ended and is still shown), a re-pick of the active profile included.
- `PROGRAM_FORMULA_KEYS` stay out of persistence, so they never leak into `graph_series_*`:
  `GraphSeries.persist` (which `_save_user_settings` runs through `persist_all`) filters them out, and `GraphSeries.restore`/`apply_saved` force-hide them.
  `GraphSeries.present_picker` lists one (as `Program: <name>`) on the live graph **only for the session whose program computes it**: marked, while the graph is that session's.
  It lists one on the session detail's metrics graph too, while it shows a program session's lines (the graph's `program_keys`, [session-detail](session-detail.md)).
  Idle preview (`ProgramSettings.refresh_live_series`, run by `sync_picker` on a pick beside Start, a program's edit, entering the Session screen, a profile load and every session ending, and by `ShownSession.clear`;
  not while a session is on the graph): when the next Start runs a program it shows the program's set via `show_program_series` before Start;
  otherwise `GraphSeries.apply_saved` restores the user's saved selection.
  Either way, and under an ended session's own stepped line too, it then puts the next Start's threshold in force, drawn as the idle line (`SessionControls.show_next_threshold`): the program's first segment target, else the Settings value ([metrics-scoring](metrics-scoring.md#scoring)).
  A graph marked with a program's lines (`program_keys`: a running program's, the idle preview's) skips `persist`, so a program's visible set never overwrites the saved manual selection:
  a timer can be picked beside Start during a program session while the graph still shows the program's set.
  The detail's metrics graph skips `persist` the same way while it shows a program session's lines.
- Legend "training now" marker: `LegendBar.set_items(items, active_text=None)` bolds the matching item and prefixes it with `"» "` (geometric triangles render as tofu in this Kivy/Roboto build).
  `LiveSessionScreen.set_training_series(key)` passes the active key to the legend (the line's colouring comes per point with the tick's scored key, [graphs](graphs.md));
  `ProgramRun`'s `SegmentStarted` sets it at each segment boundary crossing, and `SessionControls._start` and `SessionControls._undo` clear it (`None`).

## The picker beside Start

`StartPicker` (`session_sections/start_picker.py`, `controls.picker`) is the one place that sets what Start runs, on a phone and a computer.

- `show(StartChoice)` gives it what is in force: `ProgramSettings._show_choice` calls it on every change of the choice or of the programs.
  Its button says it in words, the kind over the length or the name.
- Its popup has a side per kind, Timer and Program, behind a `ChoiceToggle`; it opens on the side in force.
  Moving between them changes nothing: a line under the toggle says what Start runs now and what a pick on the side shown turns off (`StartChoice.says`).
  The popup is as tall as its timer side whichever is shown (`make_scroll_popup(as_tall_as=)`), so the toggle stays under the finger, and a longer list of programs scrolls.
- A pick closes the popup and goes to `ProgramSettings.on_timer(minutes)` (None: no limit), which turns a program off, or `on_program(id)`.
  The choice in force is ringed and ticked (`StyledButton.chosen`), as a list's current choice is.
- "Manage programs in Settings ›" is its `on_manage` hook: Settings with the Programs fold open at the top of the screen, the others closed (`SettingsScreen.show_programs`).

A program is drawn as `ProgramGraphic` (`widgets/program_graphic.py`): a bar per segment, as wide as its share of the time, as high as its target, in the colour the graphs draw its metric in.
A list gives its rows one scale (`highest_target`), so their bars compare.

## Settings › Programs and a program's page

- The fold (`ProgramsSection`, `settings_sections/programs.py`) lists the programs, a `ProgramCard` each; the one Start runs says so.
  It picks nothing: a tap opens the program's page, and Back finds the list scrolled as it was left, with a program more or fewer too (`keep_place` of its fold).
- The page (`ProgramScreen`, `program_screen.py`, the screen `program`) shows the program it is given and reports each edit through a hook; `ProgramEditing` (`program_editing.py`) stores each edit as it is made.
  There is no Save, so no unsaved state to ask about on leaving.
  - A new program is stored with its first edit; one left as it came is dropped, and a toast says so.
  - The name typed is kept once the typing settles (`after_settle`), or when the page or the app is left (`keep_name`); a name that is empty or taken is refused under the field.
  - A deleted segment or program goes at once, with Undo in a toast ([ui-theme](ui-theme.md#widgets)).
    Undo puts it back in its place, on the program as it is by then; a program whose name was given away meanwhile, on an open page too, comes back numbered.
    Deleting the program Start runs leaves its id as the choice, which runs the timer meanwhile: Undo gives Start its program back unless something was picked since.
  - While a session runs, a line says that a change waits for the next Start, put there and taken away by the session's start and ending too (`SessionSettings`).
- A segment is edited in a `SegmentDialog` (`program_sections/segment_dialog.py`), its values as a program stores them (`segment()`), its place moved by two arrows; Done hands it over, any other close leaves it as it was.
  The last segment's end cue never plays, the session's end sound does, so words stand in its place; the cue it has is kept for when it is moved up.
- Per-segment **sound** (issue #10): "Usual sound" is the Settings → Audio choice in force at Start, else Rain, Tone or a file.
  The source switches at each segment boundary via `set_active_feedback` (setVolume-only, tick-/lock-safe).
  See [audio.md](audio.md) for the engine architecture.
